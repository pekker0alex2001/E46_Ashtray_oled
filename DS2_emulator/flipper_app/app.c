#include <furi.h>
#include <furi_hal_serial.h>
#include <furi_hal_serial_control.h>
#include <expansion/expansion.h>
#include <gui/gui.h>
#include <gui/view.h>
#include <gui/view_dispatcher.h>
#include "bmw_ds2_ecu_icons.h"
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

#define TAG "BMW_DS2_ECU"
#define VIEW_ID_MAIN 0
#define ECU_ADDRESS 0x12
#define RX_FRAME_MAX 64
#define PARAM_COUNT 13
#define ECU_ID_COMMAND 0x00
#define ECU_ID_ACK 0xA0
#define ECU_ID_STRING "1430844"
#define WORKER_FLAG_DATA (1U << 0)
#define WORKER_FLAG_EXIT (1U << 1)

typedef struct BmwDs2App BmwDs2App;
typedef struct {
    BmwDs2App* app;
} AppViewModel;

struct BmwDs2App {
    Gui* gui;
    ViewDispatcher* dispatcher;
    View* main_view;

    Expansion* expansion;
    FuriHalSerialHandle* serial;
    FuriStreamBuffer* rx_stream;
    FuriThread* worker;
    FuriMutex* values_mutex;
    bool running;
    bool uart_error;
    uint8_t selected_item;
    InputKey repeat_key;
    uint8_t repeat_count;

    int32_t values[PARAM_COUNT];
};

// Order is also the Flipper menu order.
static const int32_t parameter_minimum[PARAM_COUNT] = {
    0, 0, 0, 0, -40, -40, -40, -24, 0, 80, -50, -50, 0};
static const int32_t parameter_maximum[PARAM_COUNT] = {
    8000, 254, 100, 255, 143, 143, 155, 72, 2550, 160, 50, 50, 100};
static const int32_t parameter_step[PARAM_COUNT] = {
    50, 2, 1, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1};
// Injection time is stored in tenths of a millisecond; battery is in tenths of a volt.
static const int32_t parameter_default[PARAM_COUNT] = {
    850, 0, 0, 50, 20, 90, 90, 10, 30, 140, 0, 0, 20};

static void serial_rx_callback(
    FuriHalSerialHandle* handle,
    FuriHalSerialRxEvent event,
    void* context) {
    BmwDs2App* app = context;
    if(event & FuriHalSerialRxEventData) {
        while(furi_hal_serial_async_rx_available(handle)) {
            uint8_t byte = furi_hal_serial_async_rx(handle);
            furi_stream_buffer_send(app->rx_stream, &byte, 1, 0);
        }
        furi_thread_flags_set(furi_thread_get_id(app->worker), WORKER_FLAG_DATA);
    }
}

static bool serial_start(BmwDs2App* app) {
    furi_mutex_acquire(app->values_mutex, FuriWaitForever);
    expansion_disable(app->expansion);
    app->serial = furi_hal_serial_control_acquire(FuriHalSerialIdUsart);
    if(!app->serial) {
        expansion_enable(app->expansion);
        furi_mutex_release(app->values_mutex);
        return false;
    }

    furi_hal_serial_init(app->serial, 9600);
    furi_hal_serial_configure_framing(
        app->serial,
        FuriHalSerialDataBits8,
        FuriHalSerialParityEven,
        FuriHalSerialStopBits1);
    furi_hal_serial_async_rx_start(app->serial, serial_rx_callback, app, true);
    app->running = true;
    app->uart_error = false;
    furi_mutex_release(app->values_mutex);
    return true;
}

static void serial_stop(BmwDs2App* app) {
    furi_mutex_acquire(app->values_mutex, FuriWaitForever);
    if(!app->serial) {
        furi_mutex_release(app->values_mutex);
        return;
    }
    furi_hal_serial_async_rx_stop(app->serial);
    furi_hal_serial_deinit(app->serial);
    furi_hal_serial_control_release(app->serial);
    app->serial = NULL;
    expansion_enable(app->expansion);
    app->running = false;
    furi_mutex_release(app->values_mutex);
}

static void toggle_ds2(BmwDs2App* app) {
    if(!app->running) {
        if(!serial_start(app)) {
            app->uart_error = true;
            FURI_LOG_E(TAG, "USART is busy");
        }
    } else {
        serial_stop(app);
        app->uart_error = false;
    }
}

static uint8_t ds2_checksum(const uint8_t* bytes, size_t length) {
    uint8_t checksum = 0;
    for(size_t i = 0; i < length; i++) checksum ^= bytes[i];
    return checksum;
}

static void ds2_send(BmwDs2App* app, const uint8_t* data, size_t data_length) {
    furi_mutex_acquire(app->values_mutex, FuriWaitForever);
    if(!app->serial || !app->running) {
        furi_mutex_release(app->values_mutex);
        return;
    }

    uint8_t frame[RX_FRAME_MAX];
    size_t frame_length = data_length + 3;
    if(frame_length > sizeof(frame)) {
        furi_mutex_release(app->values_mutex);
        return;
    }
    frame[0] = ECU_ADDRESS;
    frame[1] = (uint8_t)frame_length;
    memcpy(&frame[2], data, data_length);
    frame[frame_length - 1] = ds2_checksum(frame, frame_length - 1);
    furi_hal_serial_tx(app->serial, frame, frame_length);
    furi_hal_serial_tx_wait_complete(app->serial);
    furi_mutex_release(app->values_mutex);
}

static void ds2_set_u16(uint8_t* data, uint8_t payload_offset, uint16_t value) {
    // data[0] is the ACK; payload offset zero is data[1].
    data[payload_offset + 1] = (uint8_t)(value >> 8);
    data[payload_offset + 2] = (uint8_t)value;
}

static uint8_t ds2_clamp_u8(int32_t value) {
    if(value < 0) value = 0;
    if(value > 255) value = 255;
    return (uint8_t)value;
}

static uint16_t ds2_clamp_u16(int32_t value) {
    if(value < 0) value = 0;
    if(value > 65535) value = 65535;
    return (uint16_t)value;
}

static void ds2_analog_reply(BmwDs2App* app) {
    uint8_t data[38] = {0};
    int32_t values[PARAM_COUNT];
    furi_mutex_acquire(app->values_mutex, FuriWaitForever);
    memcpy(values, app->values, sizeof(values));
    furi_mutex_release(app->values_mutex);

    data[0] = 0xA0;

    // Payload offsets and inverse scaling match Program/V0.1/processes/ds2_handler.py.
    ds2_set_u16(data, 0, ds2_clamp_u16(values[0])); // Engine speed, 0x00, RPM
    data[3] = ds2_clamp_u8(values[1]); // Vehicle speed, 0x02, km/h
    data[5] = ds2_clamp_u8((int32_t)(values[2] * 2.56f + 0.5f)); // TPS, 0x04, percent
    ds2_set_u16(data, 5, ds2_clamp_u16(values[3] * 4)); // MAF, 0x05, quarter g/s
    data[8] = ds2_clamp_u8((int32_t)(((values[4] + 48) / 0.75f) + 0.5f)); // IAT, 0x07
    data[9] = ds2_clamp_u8((int32_t)(((values[5] + 48) / 0.75f) + 0.5f)); // Coolant, 0x08
    data[10] = ds2_clamp_u8((int32_t)(((values[6] + 48) / 0.796078431f) + 0.5f)); // Oil, 0x09
    data[12] = ds2_clamp_u8((int32_t)(((72 - values[7]) / 0.375f) + 0.5f)); // Ignition, 0x0B
    ds2_set_u16(data, 0x0C, ds2_clamp_u16(values[8] * 25)); // Injection, 0x0C, 0.004 ms/count
    data[21] = ds2_clamp_u8((int32_t)(values[9] / 1.0196078f + 0.5f)); // Battery, 0x14
    ds2_set_u16(data, 0x15, ds2_clamp_u16((int32_t)((values[10] + 50) / 0.0015258789f + 0.5f)));
    ds2_set_u16(data, 0x17, ds2_clamp_u16((int32_t)((values[11] + 50) / 0.0015258789f + 0.5f)));
    ds2_set_u16(data, 0x1D, ds2_clamp_u16((int32_t)(values[12] / 0.021194781f + 0.5f)));
    ds2_send(app, data, sizeof(data));
}

static void ds2_ecu_id_reply(BmwDs2App* app) {
    // The Pico's DS2 handler requests 7 ID bytes after the 0xA0 ACK byte.
    // Keep this ID in sync with BATTERY_OFFSETS in processes/ds2_handler.py.
    const uint8_t data[] = {ECU_ID_ACK, ECU_ID_STRING[0], ECU_ID_STRING[1], ECU_ID_STRING[2],
                            ECU_ID_STRING[3], ECU_ID_STRING[4], ECU_ID_STRING[5], ECU_ID_STRING[6]};
    ds2_send(app, data, sizeof(data));
}

static void ds2_process_frame(BmwDs2App* app, const uint8_t* frame, size_t length) {
    if(length < 4 || frame[0] != ECU_ADDRESS || frame[1] != length) return;
    if(ds2_checksum(frame, length - 1) != frame[length - 1]) return;

    // For request 12 04 00 16, byte 3 is the XOR checksum, not a parameter.
    if(length == 4 && frame[2] == ECU_ID_COMMAND) {
        ds2_ecu_id_reply(app);
    } else if(length == 5 && frame[2] == 0x0B && frame[3] == 0x03) {
        ds2_analog_reply(app);
    } else {
        const uint8_t nack[] = {0xFF};
        ds2_send(app, nack, sizeof(nack));
    }
}

static int32_t communication_worker(void* context) {
    BmwDs2App* app = context;
    uint8_t frame[RX_FRAME_MAX];
    size_t frame_length = 0;
    size_t expected_length = 0;

    while(true) {
        uint32_t flags = furi_thread_flags_wait(
            WORKER_FLAG_DATA | WORKER_FLAG_EXIT, FuriFlagWaitAny, FuriWaitForever);
        if(flags & FuriFlagError) continue;
        if(flags & WORKER_FLAG_EXIT) break;

        uint8_t byte = 0;
        while(furi_stream_buffer_receive(app->rx_stream, &byte, 1, 0) == 1) {
            if(frame_length == 0 && byte != ECU_ADDRESS) continue;
            if(frame_length >= sizeof(frame)) {
                frame_length = 0;
                expected_length = 0;
                continue;
            }
            frame[frame_length++] = byte;
            if(frame_length == 2) {
                expected_length = frame[1];
                if(expected_length < 4 || expected_length > sizeof(frame)) {
                    frame_length = 0;
                    expected_length = 0;
                }
            }
            if(expected_length && frame_length == expected_length) {
                ds2_process_frame(app, frame, frame_length);
                frame_length = 0;
                expected_length = 0;
            }
        }
    }
    return 0;
}

static void draw_row_icon(Canvas* canvas, uint8_t item, int32_t y) {
    int32_t cx = 7;
    int32_t cy = y + 5;
    if(item < 2) {
        canvas_draw_circle(canvas, cx, cy, 4);
        canvas_draw_line(canvas, cx, cy, cx + 3, cy - 3);
        canvas_draw_disc(canvas, cx, cy, 1);
    } else if(item >= 4 && item <= 6) {
        canvas_draw_frame(canvas, cx - 2, y + 1, 4, 7);
        canvas_draw_disc(canvas, cx, y + 9, 2);
        canvas_draw_line(canvas, cx, y + 3, cx, y + 8);
    } else if(item == 3) {
        canvas_draw_frame(canvas, cx - 5, y + 2, 10, 6);
        canvas_draw_line(canvas, cx - 3, y + 6, cx + 3, y + 3);
        canvas_draw_disc(canvas, cx, y + 6, 1);
    } else if(item == 9) {
        canvas_draw_frame(canvas, cx - 5, y + 2, 9, 7);
        canvas_draw_frame(canvas, cx + 4, y + 4, 2, 3);
        canvas_draw_line(canvas, cx - 3, y + 5, cx, y + 5);
        canvas_draw_line(canvas, cx - 1, y + 3, cx - 1, y + 7);
    } else if(item == 7) {
        canvas_draw_line(canvas, cx - 5, y + 3, cx - 2, y + 3);
        canvas_draw_line(canvas, cx - 2, y + 3, cx, y + 1);
        canvas_draw_line(canvas, cx, y + 1, cx + 2, y + 3);
        canvas_draw_line(canvas, cx + 2, y + 3, cx + 5, y + 3);
        canvas_draw_line(canvas, cx - 5, y + 7, cx - 2, y + 7);
        canvas_draw_line(canvas, cx - 2, y + 7, cx, y + 5);
        canvas_draw_line(canvas, cx, y + 5, cx + 2, y + 7);
        canvas_draw_line(canvas, cx + 2, y + 7, cx + 5, y + 7);
    } else {
        canvas_draw_circle(canvas, cx - 2, cy, 2);
        canvas_draw_circle(canvas, cx + 3, cy, 2);
        canvas_draw_line(canvas, cx, cy - 1, cx + 1, cy - 1);
        canvas_draw_line(canvas, cx, cy + 1, cx + 1, cy + 1);
    }
}

static void app_view_draw(Canvas* canvas, void* context) {
    AppViewModel* model = context;
    BmwDs2App* app = model->app;
    int32_t values[PARAM_COUNT];
    static const char* const row_names[PARAM_COUNT + 1] = {
        "Engine speed", "Vehicle speed", "TPS", "MAF load", "IAT temp", "Coolant temp",
        "Oil temp", "Ignition adv.", "Injection time", "Battery voltage", "Fuel trim 1",
        "Fuel trim 2", "Engine load", "DS2"};
    char row_value[16];

    furi_mutex_acquire(app->values_mutex, FuriWaitForever);
    memcpy(values, app->values, sizeof(values));
    furi_mutex_release(app->values_mutex);

    canvas_clear(canvas);
    canvas_set_color(canvas, ColorBlack);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 3, 9, "BMW DS2 ECU");
    if(app->running) {
        canvas_draw_rbox(canvas, 94, 1, 32, 11, 2);
        canvas_set_color(canvas, ColorWhite);
        canvas_draw_str(canvas, 99, 9, "LIVE");
        canvas_set_color(canvas, ColorBlack);
    } else if(app->uart_error) {
        canvas_draw_frame(canvas, 94, 1, 32, 11);
        canvas_draw_str(canvas, 97, 9, "BUSY");
    } else {
        canvas_draw_rframe(canvas, 94, 1, 32, 11, 2);
        canvas_draw_str(canvas, 98, 9, "OFF");
    }
    canvas_draw_line(canvas, 0, 12, 127, 12);

    uint8_t first_item = app->selected_item >= 4 ? app->selected_item - 3 : 0;
    for(uint8_t row = 0; row < 4; row++) {
        uint8_t item = first_item + row;
        int32_t y = 13 + (row * 11);
        if(item > PARAM_COUNT) break;

        bool selected = item == app->selected_item;
        if(selected) {
            canvas_set_color(canvas, ColorBlack);
            canvas_draw_box(canvas, 0, y, 128, 11);
            canvas_set_color(canvas, ColorWhite);
        } else {
            canvas_set_color(canvas, ColorBlack);
        }

        draw_row_icon(canvas, item, y);
        canvas_set_font(canvas, FontSecondary);
        canvas_draw_str(canvas, 16, y + 8, row_names[item]);

        if(item < PARAM_COUNT) {
            if(item == 8 || item == 9) {
                snprintf(
                    row_value,
                    sizeof(row_value),
                    "%ld.%ld",
                    (long)(values[item] / 10),
                    (long)(values[item] % 10));
            } else {
                snprintf(row_value, sizeof(row_value), "%ld", (long)values[item]);
            }
        } else if(app->uart_error) {
            snprintf(row_value, sizeof(row_value), "BUSY");
        } else {
            snprintf(row_value, sizeof(row_value), "%s", app->running ? "ON" : "OFF");
        }
        uint16_t value_width = canvas_string_width(canvas, row_value);
        canvas_draw_str(canvas, 126 - value_width, y + 8, row_value);
        if(!selected) canvas_draw_line(canvas, 16, y + 10, 127, y + 10);
    }

    canvas_set_color(canvas, ColorBlack);
    canvas_draw_line(canvas, 0, 57, 127, 57);
    canvas_draw_icon(canvas, 1, 57, &I_ButtonLeft_4x7);
    canvas_draw_icon(canvas, 8, 57, &I_ButtonRight_4x7);
    canvas_draw_str(canvas, 17, 63, "ROW");
    canvas_draw_icon(canvas, 42, 59, &I_ButtonUp_7x4);
    canvas_draw_icon(canvas, 50, 59, &I_ButtonDown_7x4);
    canvas_draw_str(canvas, 59, 63, "VALUE");
    canvas_draw_icon(canvas, 100, 57, &I_ButtonCenter_7x7);
    canvas_draw_str(canvas, 109, 63, "OK");
}

static bool app_view_input(InputEvent* event, void* context) {
    BmwDs2App* app = context;
    if(event->type == InputTypeRelease) {
        if(event->key == app->repeat_key) app->repeat_count = 0;
        return false;
    }

    bool repeated = event->type == InputTypeRepeat;
    if(event->type != InputTypePress && !repeated) return false;
    if(repeated) {
        if(event->key != app->repeat_key ||
           (event->key != InputKeyUp && event->key != InputKeyDown &&
            event->key != InputKeyLeft && event->key != InputKeyRight)) {
            return false;
        }
        if(app->repeat_count < 20) app->repeat_count++;
    } else {
        app->repeat_key = event->key;
        app->repeat_count = 0;
    }

    uint8_t item = app->selected_item;
    if(event->key == InputKeyUp) {
        if(item > 0) app->selected_item--;
    } else if(event->key == InputKeyDown) {
        if(item < PARAM_COUNT) app->selected_item++;
    } else if(event->key == InputKeyLeft || event->key == InputKeyRight) {
        if(item < PARAM_COUNT) {
            int32_t multiplier = 1;
            if(repeated && app->repeat_count >= 12) {
                multiplier = 20;
            } else if(repeated && app->repeat_count >= 4) {
                multiplier = 5;
            }
            int32_t adjustment = parameter_step[item] * multiplier;
            if(event->key == InputKeyLeft) adjustment = -adjustment;
            furi_mutex_acquire(app->values_mutex, FuriWaitForever);
            int32_t value = app->values[item] + adjustment;
            if(value < parameter_minimum[item]) value = parameter_minimum[item];
            if(value > parameter_maximum[item]) value = parameter_maximum[item];
            app->values[item] = value;
            furi_mutex_release(app->values_mutex);
        }
    } else if(event->key == InputKeyOk && item == PARAM_COUNT && !repeated) {
        toggle_ds2(app);
    } else {
        return false;
    }

    AppViewModel* model = view_get_model(app->main_view);
    UNUSED(model);
    view_commit_model(app->main_view, true);
    return true;
}

static bool app_navigation_callback(void* context) {
    BmwDs2App* app = context;
    view_dispatcher_stop(app->dispatcher);
    return true;
}

static void app_free(BmwDs2App* app) {
    serial_stop(app);
    furi_thread_flags_set(furi_thread_get_id(app->worker), WORKER_FLAG_EXIT);
    furi_thread_join(app->worker);
    furi_thread_free(app->worker);
    furi_stream_buffer_free(app->rx_stream);
    furi_mutex_free(app->values_mutex);

    view_dispatcher_remove_view(app->dispatcher, VIEW_ID_MAIN);
    view_dispatcher_free(app->dispatcher);
    view_free(app->main_view);
    furi_record_close(RECORD_GUI);
    furi_record_close(RECORD_EXPANSION);
    free(app);
}

int32_t bmw_ds2_ecu_app(void* p) {
    UNUSED(p);
    BmwDs2App* app = malloc(sizeof(BmwDs2App));
    furi_check(app);
    memset(app, 0, sizeof(BmwDs2App));

    memcpy(app->values, parameter_default, sizeof(parameter_default));
    app->gui = furi_record_open(RECORD_GUI);
    app->expansion = furi_record_open(RECORD_EXPANSION);
    app->values_mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    app->rx_stream = furi_stream_buffer_alloc(512, 1);
    app->worker = furi_thread_alloc();
    app->dispatcher = view_dispatcher_alloc();
    app->main_view = view_alloc();

    view_allocate_model(app->main_view, ViewModelTypeLocking, sizeof(AppViewModel));
    AppViewModel* view_model = view_get_model(app->main_view);
    view_model->app = app;
    view_commit_model(app->main_view, false);
    view_set_context(app->main_view, app);
    view_set_draw_callback(app->main_view, app_view_draw);
    view_set_input_callback(app->main_view, app_view_input);
    view_dispatcher_set_event_callback_context(app->dispatcher, app);
    view_dispatcher_set_navigation_event_callback(app->dispatcher, app_navigation_callback);
    view_dispatcher_attach_to_gui(app->dispatcher, app->gui, ViewDispatcherTypeFullscreen);
    view_dispatcher_add_view(app->dispatcher, VIEW_ID_MAIN, app->main_view);
    view_dispatcher_switch_to_view(app->dispatcher, VIEW_ID_MAIN);

    furi_thread_set_name(app->worker, "BMW_DS2_RX");
    furi_thread_set_stack_size(app->worker, 2048);
    furi_thread_set_callback(app->worker, communication_worker);
    furi_thread_set_context(app->worker, app);
    furi_thread_start(app->worker);

    view_dispatcher_run(app->dispatcher);
    app_free(app);
    return 0;
}

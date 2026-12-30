/* ============================================================================
 * PipeGuard-RV Real C Benchmark 4: IoT Integer PID & Threshold Controller
 * Exercises signed arithmetic, saturation clamps, and control-loop branches.
 * ============================================================================ */
#include <stdint.h>

static const int16_t sensor[24] = {
    10, 14, 19, 25, 31, 38, 44, 49, 53, 55, 54, 52,
    50, 48, 47, 49, 51, 50, 50, 62, 70, 58, 51, 50
};

int main(void) {
    const int32_t setpoint = 50;
    int32_t integral = 0;
    int32_t prev_err = 0;
    int32_t actuator_acc = 0;
    int32_t alarm_count = 0;

    for (int32_t i = 0; i < 24; i++) {
        int32_t err = setpoint - (int32_t)sensor[i];
        integral += err;
        if (integral > 128) {
            integral = 128;
        } else if (integral < -128) {
            integral = -128;
        }

        int32_t deriv = err - prev_err;
        prev_err = err;

        /* P = err/2, I = integral/8, D = deriv/4 (pure RV32I shifts) */
        int32_t cmd = (err >> 1) + (integral >> 3) + (deriv >> 2);
        if (cmd > 32) {
            cmd = 32;
            alarm_count++;
        } else if (cmd < -32) {
            cmd = -32;
            alarm_count++;
        }

        actuator_acc += cmd;
    }

    return (int)((actuator_acc << 8) ^ (alarm_count & 0xFF));
}

/* ============================================================================
 * PipeGuard-RV Real C Benchmark 1: CRC-8 (Polynomial 0x07)
 * Exercises nested bit loops, byte loads, and data-dependent branches.
 * ============================================================================ */
#include <stdint.h>

static const uint8_t msg[16] = {
    0x31, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38,
    0x39, 0x50, 0x49, 0x50, 0x45, 0x47, 0x52, 0x44
};

int main(void) {
    uint32_t crc = 0x00u;

    for (uint32_t i = 0; i < 16u; i++) {
        crc ^= (uint32_t)msg[i];
        for (uint32_t bit = 0; bit < 8u; bit++) {
            if (crc & 0x80u) {
                crc = ((crc << 1) ^ 0x07u) & 0xFFu;
            } else {
                crc = (crc << 1) & 0xFFu;
            }
        }
    }

    return (int)crc;
}

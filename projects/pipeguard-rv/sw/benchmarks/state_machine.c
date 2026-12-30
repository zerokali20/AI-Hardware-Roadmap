/* ============================================================================
 * PipeGuard-RV Real C Benchmark 5: Protocol Frame State Machine
 * Exercises multi-way branch dispatch (FSM) over an incoming byte stream.
 * Frame format: 0xAA, LEN, PAYLOAD[0..LEN-1], XOR_CHECKSUM
 * ============================================================================ */
#include <stdint.h>

static const uint8_t stream[20] = {
    0x00, 0xFF,                         /* noise bytes */
    0xAA, 0x03, 0x10, 0x20, 0x30, 0x00, /* valid frame 1: 10^20^30 = 0x00 */
    0x55,                               /* noise */
    0xAA, 0x02, 0x05, 0x0A, 0x0F,       /* valid frame 2: 05^0A = 0x0F */
    0xAA, 0x02, 0x01, 0x02, 0xFF,       /* bad checksum frame */
    0x00
};

int main(void) {
    uint32_t state = 0u; /* 0=SYNC, 1=LEN, 2=PAYLOAD, 3=CKSUM */
    uint32_t rem = 0u;
    uint32_t cksum = 0u;
    uint32_t payload_sum = 0u;
    uint32_t cur_sum = 0u;
    uint32_t valid_frames = 0u;

    for (uint32_t i = 0; i < 20u; i++) {
        uint32_t b = (uint32_t)stream[i];
        if (state == 0u) {
            if (b == 0xAAu) {
                state = 1u;
            }
        } else if (state == 1u) {
            if (b > 0u && b <= 8u) {
                rem = b;
                cksum = 0u;
                cur_sum = 0u;
                state = 2u;
            } else {
                state = 0u;
            }
        } else if (state == 2u) {
            cksum ^= b;
            cur_sum += b;
            rem--;
            if (rem == 0u) {
                state = 3u;
            }
        } else {
            if (b == cksum) {
                valid_frames++;
                payload_sum += cur_sum;
            }
            state = 0u;
        }
    }

    return (int)((valid_frames << 16) | (payload_sum & 0xFFFFu));
}

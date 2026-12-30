/* ============================================================================
 * PipeGuard-RV Real C Benchmark 2: Insertion Sort
 * Exercises nested loops, array loads/stores, and load-use pipeline hazards.
 * ============================================================================ */
#include <stdint.h>

static int32_t data[12] = {
    42, -7, 19, 0, 88, -31, 5, 19, 102, -1, 14, 7
};

int main(void) {
    for (int32_t i = 1; i < 12; i++) {
        int32_t key = data[i];
        int32_t j = i - 1;
        while (j >= 0 && data[j] > key) {
            data[j + 1] = data[j];
            j--;
        }
        data[j + 1] = key;
    }

    /* Order-sensitive rolling hash using only RV32I shifts and adds */
    uint32_t hash = 0u;
    for (int32_t i = 0; i < 12; i++) {
        hash = ((hash << 3) ^ (hash >> 2)) + (uint32_t)data[i];
    }

    return (int)hash;
}

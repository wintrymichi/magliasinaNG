/* The changed bytes between two versions of one file (zip_patch.py). The result is a list of steps, numbers as LEB128:
     literal length, literal bytes, copy length, copy place (zigzag, from where the last copy ended plus the literals)
   A place stays 0 while old and new run side by side, the usual case: a shape built again with a few other bytes. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define WIN 24          /* bytes that must agree before a copy from another place starts */
#define STEP 8          /* old places remembered */
#define SIDE 8          /* bytes that must agree to go on side by side */

static uint64_t rd(const uint8_t *p) { uint64_t v; memcpy(&v, p, 8); return v; }

static uint32_t hash(const uint8_t *p, int bits)
{
    uint64_t h = rd(p) * 0x9E3779B97F4A7C15ull;
    h = (h ^ (h >> 29) ^ rd(p + 8)) * 0xBF58476D1CE4E5B9ull;
    h = (h ^ (h >> 32) ^ rd(p + 16)) * 0x94D049BB133111EBull;
    return (uint32_t)(h >> (64 - bits));
}

static int64_t put(uint8_t *out, int64_t at, int64_t cap, uint64_t v)
{
    do {
        if (at >= cap) return -1;
        out[at++] = (uint8_t)((v & 127) | (v > 127 ? 128 : 0));
        v >>= 7;
    } while (v);
    return at;
}

/* Bytes written to out, or -1 when they would pass cap (not worth a patch) or memory is short. */
int64_t zip_delta(const uint8_t *a, int64_t na, const uint8_t *b, int64_t nb, uint8_t *out, int64_t cap)
{
    int bits = 12;
    while (bits < 26 && ((int64_t)1 << bits) < na / STEP * 2) bits++;
    uint32_t *tab = calloc((size_t)1 << bits, 4);       /* place / STEP + 1 */
    if (!tab) return -1;
    for (int64_t p = (na - WIN) / STEP * STEP; na >= WIN && p >= 0; p -= STEP)
        tab[hash(a + p, bits)] = (uint32_t)(p / STEP + 1);

    int64_t at = 0, lit = 0, i = 0, side = 0;           /* side: old place beside new place i */
    while (i < nb) {
        int64_t from = -1;
        if (side >= 0 && side + SIDE <= na && i + SIDE <= nb && rd(a + side) == rd(b + i)) from = side;
        else if (i + WIN <= nb) {
            uint32_t t = tab[hash(b + i, bits)];
            if (t) {
                int64_t p = (int64_t)(t - 1) * STEP;
                if (!memcmp(a + p, b + i, WIN)) from = p;
            }
        }
        if (from < 0) { i++; side++; continue; }
        int64_t start = i;
        while (start > lit && from > 0 && a[from - 1] == b[start - 1]) { start--; from--; }
        int64_t n = i - start;
        while (from + n < na && start + n < nb && a[from + n] == b[start + n]) n++;
        int64_t d = from - (side - (i - start));        /* against the place side by side */
        at = put(out, at, cap, (uint64_t)(start - lit));
        if (at < 0 || at + (start - lit) > cap) { free(tab); return -1; }
        memcpy(out + at, b + lit, (size_t)(start - lit));
        at = put(out, at + (start - lit), cap, (uint64_t)n);
        if (at >= 0) at = put(out, at, cap, d < 0 ? ((uint64_t)(-d) << 1) - 1 : (uint64_t)d << 1);
        if (at < 0) { free(tab); return -1; }
        i = lit = start + n;
        side = from + n;
    }
    free(tab);
    if (lit < nb) {
        at = put(out, at, cap, (uint64_t)(nb - lit));
        if (at < 0 || at + (nb - lit) > cap) return -1;
        memcpy(out + at, b + lit, (size_t)(nb - lit));
        at += nb - lit;
    }
    return at;
}

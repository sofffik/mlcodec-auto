/* The screen of the law search. A set is k atoms (rows of X); is a constant plus a combination of them zero within their rounding?
 *   fdlw_fit    coefficients from random draws of k + 3 rows, counted on other rows
 *   fdlw_signs  coefficients +1 / -1 and a given constant, nothing fitted: enough for a dozen rows, and for tables with many spoiled rows
 * Copyright (c) 2026 Sofia Budman. PolyForm Noncommercial 1.0.0; any commercial use needs a written licence (LICENSE.md). */
#include <math.h>
#include <stdint.h>
#include <string.h>
#if defined(__x86_64__) || defined(_M_X64)
#include <cpuid.h>
#endif
#if defined(_WIN32)
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif
#define KMAX 8
/* may the second build of this file, for AVX2 and FMA, be used here */
API int fdlw_wide(void) {
#if defined(__x86_64__) || defined(_M_X64)
    unsigned a, b, c, d, lo, hi; if (!__get_cpuid(1, &a, &b, &c, &d) || !(c >> 27 & 1) || !(c >> 12 & 1)) return 0;      /* the system saves wide registers; FMA */
    __asm__ volatile("xgetbv" : "=a"(lo), "=d"(hi) : "c"(0)); if ((lo & 6) != 6) return 0;
    return __get_cpuid_count(7, 0, &a, &b, &c, &d) && (b >> 5 & 1);
#else
    return 0;
#endif
}
#define NMAX 192
static inline uint64_t next(uint64_t *s) { uint64_t x = *s; x ^= x << 13; x ^= x >> 7; x ^= x << 17; return *s = x; }

#define SUM(v) _Pragma(STR(omp simd reduction(+:v)))
#define STR(x) #x
/* least squares y ~ c0 + sum c_i A_i with weights w, modified Gram-Schmidt; 0: the inputs depend on each other. sd (or 0): the error of c_i for
 * misses of size 1, sqrt of the diagonal of (Q'Q)^-1; rest (or 0): the sum of the squares left */
static int solve(int p, int n, double A[KMAX][NMAX], const double *restrict y, const double *restrict w, double *c, double *c0, double *sd, double *rest) {
    static _Thread_local double Q[KMAX][NMAX], z[NMAX]; double R[KMAX][KMAX], u[KMAX], sw = 0, my = 0;
    SUM(sw) for (int q = 0; q < n; q++) sw += w[q] * w[q];
    SUM(my) for (int q = 0; q < n; q++) my += w[q] * w[q] * y[q];
    my /= sw; for (int q = 0; q < n; q++) z[q] = w[q] * (y[q] - my);
    for (int i = 0; i < p; i++) {
        double m = 0, v = 0, big = 0, x = 0; const double *restrict a = A[i]; double *restrict b = Q[i];
        SUM(m) for (int q = 0; q < n; q++) m += w[q] * w[q] * a[q];
        u[i] = m /= sw;
        SUM(v) for (int q = 0; q < n; q++) { b[q] = w[q] * (a[q] - m); v += b[q] * b[q]; }
        SUM(big) for (int q = 0; q < n; q++) big += w[q] * a[q] * w[q] * a[q];
        for (int e = 0; e < i; e++) { const double *restrict h = Q[e]; double t = 0; SUM(t) for (int q = 0; q < n; q++) t += h[q] * b[q]; R[e][i] = t; for (int q = 0; q < n; q++) b[q] -= t * h[q]; }
        SUM(x) for (int q = 0; q < n; q++) x += b[q] * b[q];
        if (!(v > 1e-26 * big) || !(x > 1e-20 * v)) return 0;
        x = sqrt(x); R[i][i] = x; x = 1 / x; for (int q = 0; q < n; q++) b[q] *= x;
    }
    for (int i = 0; i < p; i++) { const double *restrict b = Q[i]; double t = 0; SUM(t) for (int q = 0; q < n; q++) t += b[q] * z[q]; c[i] = t; for (int q = 0; q < n; q++) z[q] -= t * b[q]; }
    for (int i = p - 1; i >= 0; i--) { for (int e = i + 1; e < p; e++) c[i] -= R[i][e] * c[e]; c[i] /= R[i][i]; }
    *c0 = my; for (int i = 0; i < p; i++) *c0 -= c[i] * u[i];
    if (rest) { double t = 0; SUM(t) for (int q = 0; q < n; q++) t += z[q] * z[q]; *rest = t; }
    if (sd) for (int i = 0; i < p; i++) {                          /* row i of R^-1 */
        double g[KMAX], t = 0; for (int e = i; e < p; e++) { double v = e == i; for (int o = i; o < e; o++) v -= g[o] * R[o][e]; g[e] = v / R[e][e]; t += g[e] * g[e]; } sd[i] = sqrt(t);
    }
    return 1;
}

/* `want` rows that have all atoms, read one after the other from a random place on: the caller has shuffled the rows, and memory is read in order */
static int gather(const double *X, const double *H, int64_t rows, const int32_t *a, int k, int want, uint64_t *s, double A[KMAX][NMAX], double h[KMAX][NMAX]) {
    int n = 0; int64_t r = (int64_t)((next(s) >> 11) % (uint64_t)rows);
    for (int t = 0; t < 8 * want && n < want; t++, r = r + 1 < rows ? r + 1 : 0) {
        int ok = 1;
        for (int i = 0; i < k && ok; i++) { double x = X[a[i] * rows + r]; ok = x - x == 0; A[i][n] = x; h[i][n] = H[a[i] * rows + r]; }
        n += ok;
    }
    return n;
}

static double tol(int p, int q, double A[KMAX][NMAX], double h[KMAX][NMAX], const double *c) {
    double t = h[p][q] + 1e-13 * fabs(A[p][q]) + 1e-300; for (int i = 0; i < p; i++) t += fabs(c[i]) * (h[i][q] + 1e-13 * fabs(A[i][q])); return t;
}

/* 1 / tol, row by row */
static void loose(int p, int n, double A[KMAX][NMAX], double h[KMAX][NMAX], const double *c, double *restrict w) {
    for (int q = 0; q < n; q++) w[q] = h[p][q] + 1e-13 * fabs(A[p][q]) + 1e-300;
    for (int i = 0; i < p; i++) { const double *restrict a = A[i], *restrict e = h[i]; double b = fabs(c[i]); for (int q = 0; q < n; q++) w[q] += b * (e[q] + 1e-13 * fabs(a[q])); }
    for (int q = 0; q < n; q++) w[q] = 1 / w[q];
}

/* out: 3 numbers a set: share within the rounding, share within 1..3 roundings, rows looked at; the last atom of a set is the target */
API int64_t fdlw_fit(const double *X, const double *H, int64_t rows, const int32_t *sets, int64_t nsets, int k, int draws, int look, uint64_t seed, float *out) {
    if (k < 2 || k > KMAX || rows < 4 || look > NMAX) return -1;
    static _Thread_local double A[KMAX][NMAX], h[KMAX][NMAX], B[KMAX][NMAX], g[KMAX][NMAX], w[NMAX], y[NMAX]; double c[KMAX], c0;
    uint64_t s = seed * 0x9E3779B97F4A7C15ull | 1; int p = k - 1, m = k + 3;
    for (int64_t j = 0; j < nsets; j++) {
        const int32_t *a = sets + j * k; float *o = out + 3 * j; o[0] = o[1] = o[2] = 0; int misses = 0, good = 0, seen = 0;
        for (int d = 0; d < draws && good < 3 && seen < 10; d++) {
            if (gather(X, H, rows, a, k, m, &s, A, h) < m) { if (++misses > 1) break; continue; }
            double lo = A[p][0], hi = lo; for (int q = 1; q < m; q++) { if (A[p][q] < lo) lo = A[p][q]; if (A[p][q] > hi) hi = A[p][q]; }
            if (!(hi - lo > 1e-12 * (fabs(hi) + fabs(lo)))) continue;
            double worst = 0;
            for (int pass = 0; pass < 3; pass++) {               /* the weights are 1 / rounding, which needs the coefficients */
                for (int q = 0; q < m; q++) w[q] = pass ? 1 / tol(p, q, A, h, c) : 1.0;
                double left; if (!solve(p, m, A, A[p], w, c, &c0, 0, &left)) { worst = INFINITY; break; }
                if (!pass) { double t2 = 0; for (int q = 0; q < m; q++) { double t = tol(p, q, A, h, c); t2 += t * t; } if (left > 1000 * t2) { worst = INFINITY; break; } }      /* no weights make up for this: the plain fit has the least sum of squares of all */
                else if (left > 1000 * m) { worst = INFINITY; break; }
                worst = 0; for (int q = 0; q < m; q++) { double r = A[p][q] - c0; for (int i = 0; i < p; i++) r -= c[i] * A[i][q]; r = fabs(r) / tol(p, q, A, h, c); if (r > worst) worst = r; }
                if (worst <= 1 || worst > 1e5) break;
            }
            if (!(worst <= 1.2)) continue;
            seen++; float was = o[0];                             /* few rows agree by chance now and then: only a law that others confirm ends the search */
            int n = gather(X, H, rows, a, k, look, &s, B, g);
            for (int again = 0; again < 3; again++) {
                int in = 0, near = 0, e = 0;
                for (int q = 0; q < n; q++) {
                    double r = B[p][q] - c0; for (int i = 0; i < p; i++) r -= c[i] * B[i][q];
                    double t = tol(p, q, B, g, c); r = fabs(r) / t; in += r <= 1; near += r > 1 && r <= 3;
                    if (r <= (again ? 2 : 6) && e < NMAX) { for (int i = 0; i < k; i++) A[i][e] = B[i][q]; w[e] = 1 / t; e++; }
                }
                if (in >= o[0] * n) { o[0] = (float)in / n; o[1] = (float)near / n; o[2] = (float)n; }
                if (again == 2 || e < k + 3) break;
                memcpy(y, A[p], sizeof(double) * e); if (!solve(p, e, A, y, w, c, &c0, 0, 0)) break;
            }
            good += o[0] >= 0.4f && (o[0] > was || was >= 0.4f);
        }
    }
    return nsets;
}

/* consts: the constants to try; out: 3 numbers a set: best share, its signs (bit i: atom i is -1) + 256 * constant, rows */
API int64_t fdlw_signs(const double *X, const double *H, int64_t rows, const int32_t *sets, int64_t nsets, int k, const double *consts, int nconst, int look, uint64_t seed, float *out) {
    if (k < 2 || k > KMAX || look > NMAX) return -1;
    static _Thread_local double A[KMAX][NMAX], h[KMAX][NMAX], T[NMAX]; uint64_t s = seed * 0x9E3779B97F4A7C15ull | 1;
    for (int64_t j = 0; j < nsets; j++) {
        const int32_t *a = sets + j * k; float *o = out + 3 * j; o[0] = o[1] = o[2] = 0; int n = 0;
        if (rows <= look) {
            for (int64_t r = 0; r < rows; r++) { int ok = 1; for (int i = 0; i < k && ok; i++) { double x = X[a[i] * rows + r]; ok = x - x == 0; A[i][n] = x; h[i][n] = H[a[i] * rows + r]; } n += ok; }
        } else n = gather(X, H, rows, a, k, look, &s, A, h);
        if (n < 6) continue;
        for (int q = 0; q < n; q++) { double t = 1e-300; for (int i = 0; i < k; i++) t += h[i][q] + 1e-13 * fabs(A[i][q]); T[q] = t; }
        for (int v = 0; v < 1 << (k - 1); v++) for (int e = 0; e < nconst; e++) {
            int in = 0;
            for (int q = 0; q < n; q++) {
                double r = A[k - 1][q] - consts[e]; for (int i = 0; i < k - 1; i++) r += v >> i & 1 ? -A[i][q] : A[i][q];
                in += fabs(r) <= T[q]; if (in + (n - q) * 1.0 < 0.4 * n) break;
            }
            if (in > o[0] * n) { o[0] = (float)in / n; o[1] = (float)(v + 256 * e); o[2] = (float)n; }
        }
    }
    return nsets;
}

/* a number known to sd: the digits that agree with a simple one (up to 3 digits) less the digits it takes to write that one */
static double digits_won(double x, double sd) {
    double a = fabs(x), best = -1e9; if (!(a > 0) || !(sd > 0)) return best;
    double e = pow(10, floor(log10(a)));
    for (int d = 0; d < 3; d++) {
        double u = e / (d == 0 ? 1 : d == 1 ? 10 : 100), r = floor(a / u + 0.5) * u, off = fabs(r - a), g = log2(a / (off > sd ? off : sd)); if (g > 40) g = 40;
        double l = r / pow(10, floor(log10(r) + 1e-9)); g -= fabs(l - 1) < 1e-9 ? 1 : 1 + 3.32 * (d + 1); if (g > best) best = g;
    }
    return best;
}

/* laws whose misses are wider than the rounding: fitted freely, are the coefficients simple numbers to more digits than it takes to
 * write them? out: one number a set, the bits won (0: no, or surely fewer than need) */
API int64_t fdlw_simple(const double *X, const double *H, int64_t rows, const int32_t *sets, int64_t nsets, int k, int look, double need, uint64_t seed, float *out) {
    if (k < 2 || k > KMAX || look > NMAX) return -1;
    static _Thread_local double A[KMAX][NMAX], h[KMAX][NMAX], w[NMAX], r[NMAX]; uint64_t s = seed * 0x9E3779B97F4A7C15ull | 1; int p = k - 1;
    for (int64_t j = 0; j < nsets; j++) {
        out[j] = 0; int n = gather(X, H, rows, sets + j * k, k, look, &s, A, h); double c[KMAX], c0; if (n < 8 * k) continue;
        for (int q = 0; q < n; q++) w[q] = 1;
        double sd[KMAX], before = 0; int weak = 0, ok = solve(p, n, A, A[p], w, c, &c0, 0, 0);
        for (int pass = 0; ok && pass < 3; pass++) {             /* weights from the rounding, rows that miss by far put aside */
            double m = 0; loose(p, n, A, h, c, w); for (int q = 0; q < n; q++) r[q] = A[p][q] - c0;
            for (int i = 0; i < p; i++) { double b = c[i]; const double *restrict a = A[i]; for (int q = 0; q < n; q++) r[q] -= b * a[q]; }
            for (int q = 0; q < n; q++) r[q] = fabs(r[q]) * w[q];
            static _Thread_local double z[NMAX]; memcpy(z, r, sizeof(double) * n);
            for (int a = 0, b = n - 1, half = n / 2; a < b;) { double v = z[half]; int i = a, e = b; while (i <= e) { while (z[i] < v) i++; while (z[e] > v) e--; if (i <= e) { double t = z[i]; z[i++] = z[e]; z[e--] = t; } } if (e < half) a = i; if (half < i) b = e; }
            m = z[n / 2]; if (pass == 1 && weak && m > 0.8 * before) { ok = 0; break; }      /* the numbers could not win enough even with errors a sixth as large, and leaving out rows does not help */
            before = m; if (m < 0.5) m = 0.5;
            for (int q = 0; q < n; q++) if (r[q] > 6 * m) w[q] *= 1e-6;
            double left; ok = solve(p, n, A, A[p], w, c, &c0, pass != 1 ? sd : 0, &left);
            if (!pass && ok) { double top = 0; left = sqrt(left / n); for (int i = 0; i < p; i++) top += log2(fabs(c[i]) / (left * sd[i]) + 1e-9) + 1.6; weak = top < need; }
        }
        if (!ok) continue;
        double e2 = 0, kept = 0; for (int q = 0; q < n; q++) { double t = A[p][q] - c0; for (int i = 0; i < p; i++) t -= c[i] * A[i][q]; t *= w[q]; if (w[q] * tol(p, q, A, h, c) > 0.5) { e2 += t * t; kept += 1; } }
        if (kept < 0.6 * n || kept < 6 * k) continue;
        e2 = sqrt(e2 / (kept - k)); double win = 0;
        for (int i = 0; i < p && win > -1e8; i++) win += digits_won(c[i], e2 * sd[i]);
        out[j] = win > 0 ? (float)win : 0;
    }
    return nsets;
}

/* ---------------- the judge: the same arithmetic as the Python lines it stands for, see _engine.py ---------------- */
#include <stdlib.h>
/* how far rounding lets a law f . A miss, row by row: scale * (lead * eps * sum |f_j A_j| + fac * (sum or max over the columns of |sum_j f_j W_ij|)) */
typedef struct { int64_t n; int32_t m, p, mode, pad; double eps, lead, fac, scale; const double *A, *W; const int32_t *on; } frame;      /* m atoms, p columns; mode 0 none, 1 max, 2 sum; on: 1 + the row of W for column i and atom j, 0 none */

static void allow(const frame *F, const double *f, double *restrict out, double *restrict g) {
    int64_t n = F->n; double e = F->eps * F->lead * F->scale, fac = F->fac * F->scale, tiny = 1e-300 * F->lead * F->scale;
    for (int64_t q = 0; q < n; q++) out[q] = 0;
    for (int j = 0; j < F->m; j++) if (f[j] != 0) { const double *a = F->A + j * n; double c = e * fabs(f[j]); for (int64_t q = 0; q < n; q++) out[q] += c * fabs(a[q]); }
    for (int64_t q = 0; q < n; q++) out[q] += tiny;
    if (!F->mode) return;
    double *top = F->mode == 1 ? g + n : 0; if (top) for (int64_t q = 0; q < n; q++) top[q] = 0;
    for (int i = 0; i < F->p; i++) {
        int used = 0;
        for (int j = 0; j < F->m; j++) if (F->on[i * F->m + j] && f[j] != 0) {
            const double *w = F->W + (int64_t)(F->on[i * F->m + j] - 1) * n; double c = f[j];
            if (!used++) for (int64_t q = 0; q < n; q++) g[q] = c * w[q]; else for (int64_t q = 0; q < n; q++) g[q] += c * w[q];
        }
        if (!used) continue;
        if (top) for (int64_t q = 0; q < n; q++) { double v = fabs(g[q]); top[q] = v > top[q] ? v : top[q]; }
        else for (int64_t q = 0; q < n; q++) out[q] += fac * fabs(g[q]);
    }
    if (top) for (int64_t q = 0; q < n; q++) out[q] += fac * top[q];
}

static double nth(double *z, int64_t n, int64_t k) {
    for (int64_t a = 0, b = n - 1; a < b;) { double v = z[a + (b - a) / 2]; int64_t i = a, e = b; while (i <= e) { while (z[i] < v) i++; while (z[e] > v) e--; if (i <= e) { double t = z[i]; z[i++] = z[e]; z[e--] = t; } } if (e < k) a = i; if (k < i) b = e; }
    return z[k];
}
/* the quantile numpy gives; z is reordered */
static double quant(double *z, int64_t n, double at) {
    double x = at * (double)(n - 1); int64_t k = (int64_t)x; double lo = nth(z, n, k), hi, d = x - (double)k; if (k + 1 >= n || d == 0) return lo;
    hi = z[k + 1]; for (int64_t q = k + 2; q < n; q++) if (z[q] < hi) hi = z[q];
    return lo + d * (hi - lo);
}
static double dot(const double *a, const double *b, int64_t n) {
    double s0 = 0, s1 = 0, s2 = 0, s3 = 0; int64_t q = 0; for (; q + 4 <= n; q += 4) { s0 += a[q] * b[q]; s1 += a[q + 1] * b[q + 1]; s2 += a[q + 2] * b[q + 2]; s3 += a[q + 3] * b[q + 3]; }
    for (; q < n; q++) s0 += a[q] * b[q];
    return (s0 + s1) + (s2 + s3);
}
/* q = |y - c . others - c0| / allowance; c: the other atoms in order, the constant last. 0: not a number somewhere */
static int quot(const frame *F, int t, const double *c, double *f, double *restrict a, double *restrict g, double *restrict q) {
    int64_t n = F->n; int k = F->m - 1; double bad = 0;
    for (int j = 0, i = 0; j < F->m; j++) f[j] = j == t ? 1 : -c[i++];
    allow(F, f, a, g); const double *y = F->A + t * n; for (int64_t r = 0; r < n; r++) q[r] = y[r] - c[k];
    for (int j = 0, i = 0; j < F->m; j++) if (j != t) { const double *x = F->A + j * n; double b = c[i++]; if (b != 0) for (int64_t r = 0; r < n; r++) q[r] -= b * x[r]; }
    for (int64_t r = 0; r < n; r++) { q[r] = fabs(q[r]) / a[r]; bad += q[r] - q[r]; }
    return bad == 0;
}

API int64_t fdlw_quot(const frame *F, int t, const double *c, double *a, double *q) {
    double *g = (double *)malloc(sizeof(double) * (2 * F->n + F->m)); if (!g) return -1; int ok = quot(F, t, c, g + 2 * F->n, a, g, q); free(g); return ok;
}
/* share of the rows within the allowance, mean miss cut at 2 */
API int64_t fdlw_hit(const frame *F, int t, const double *c, double *out) {
    int64_t n = F->n; double *g = (double *)malloc(sizeof(double) * (4 * n + F->m)), *q = g + 2 * n; if (!g) return -1; int ok = quot(F, t, c, g + 4 * n, q + n, g, q); double in = 0, s = 0;
    for (int64_t r = 0; r < n; r++) { in += q[r] <= 1; s += q[r] < 2 ? q[r] : 2; }
    out[0] = in / (double)n; out[1] = s / (double)n; free(g); return ok;
}

/* least squares on the rows that agree, weights from the allowance, until the rows stay the same. fixed: 1 for numbers that c already holds.
 * -> 1 c is the answer, 0 there is none, 2 the terms depend on each other or a number overflowed: ask numpy */
API int64_t fdlw_agree(const frame *F, int t, const uint8_t *fixed, double *c, const double *start) {
    int64_t n = F->n; int k = F->m - 1, nf = 0, ids[129]; if (k > 127 || n < 2) return 2;
    for (int i = 0; i <= k; i++) if (!fixed[i]) ids[nf++] = i;
    double *B = (double *)malloc(sizeof(double) * ((nf + 7) * n + F->m)); uint8_t *keep = (uint8_t *)malloc(2 * n), *now = keep + n; int64_t res = 2; static _Thread_local double R[129][129]; if (!B || !keep) { free(B); free(keep); return 2; }
    double *z = B + (nf + 1) * n, *g = z + n, *a = g + 2 * n, *q = a + n, *s = q + n, *f = s + n; const double *y = F->A + t * n, *col[129];
    { int i = 0; for (int j = 0; j < F->m; j++) if (j != t) col[i++] = F->A + j * n; col[k] = 0; }
    for (int64_t r = 0; r < n; r++) { z[r] = y[r]; keep[r] = 1; }
    for (int i = 0; i <= k; i++) if (fixed[i] && c[i] != 0) { if (i == k) for (int64_t r = 0; r < n; r++) z[r] -= c[k]; else for (int64_t r = 0; r < n; r++) z[r] -= c[i] * col[i][r]; }
    if (start) {
        if (!quot(F, t, start, f, a, g, q)) goto end;
        memcpy(s, q, sizeof(double) * n); double lim = 2.5 * quant(s, n, 0.6); if (lim < 2) lim = 2; for (int64_t r = 0; r < n; r++) keep[r] = q[r] <= lim;
    } else { for (int j = 0; j < F->m; j++) f[j] = j == t; allow(F, f, a, g); double bad = 0; for (int64_t r = 0; r < n; r++) bad += a[r] - a[r]; if (bad != 0) goto end; }
    for (int it = 0; it < 14; it++) {
        int64_t m = 0; for (int64_t r = 0; r < n; r++) m += keep[r]; if (m < nf + 2) { res = 0; goto end; }
        memcpy(s, a, sizeof(double) * n); double lo = 1e-3 * quant(s, n, 0.5) + 1e-300, u[129]; m = 0;
        for (int64_t r = 0; r < n; r++) if (keep[r]) { double w = 1 / (a[r] > lo ? a[r] : lo); s[m] = w; for (int e = 0; e < nf; e++) B[e * n + m] = w * (ids[e] == k ? 1.0 : col[ids[e]][r]); B[nf * n + m] = w * z[r]; m++; }
        for (int e = 0; e < nf; e++) {
            double *b = B + e * n, big = 0; for (int64_t r = 0; r < m; r++) { double v = fabs(b[r]); big = v > big ? v : big; }
            u[e] = big > 0 ? big : 1; for (int64_t r = 0; r < m; r++) b[r] /= u[e];
        }
        double *zz = B + nf * n, x[129];
        for (int e = 0; e < nf; e++) {
            double *b = B + e * n, v = dot(b, b, m);
            for (int pass = 0; pass < 2; pass++) for (int o = 0; o < e; o++) { const double *h = B + o * n; double d = dot(h, b, m); R[o][e] = pass ? R[o][e] + d : d; for (int64_t r = 0; r < m; r++) b[r] -= d * h[r]; }
            double w = dot(b, b, m); if (!(w > 1e-22 * v)) goto end;
            w = sqrt(w); R[e][e] = w; for (int64_t r = 0; r < m; r++) b[r] /= w;
            x[e] = dot(b, zz, m); for (int64_t r = 0; r < m; r++) zz[r] -= x[e] * b[r];
        }
        for (int e = nf - 1; e >= 0; e--) { for (int o = e + 1; o < nf; o++) x[e] -= R[e][o] * x[o]; x[e] /= R[e][e]; }
        for (int e = 0; e < nf; e++) { double v = x[e] / u[e]; if (!(v - v == 0)) goto end; c[ids[e]] = v; }
        if (!quot(F, t, c, f, a, g, q)) goto end;
        memcpy(s, q, sizeof(double) * n); double lim = 2.5 * quant(s, n, 0.5); if (lim < 1) lim = 1; int same = 1;
        for (int64_t r = 0; r < n; r++) { now[r] = q[r] <= lim; same &= now[r] == keep[r]; }
        if (it && same) break;
        memcpy(keep, now, n);
    }
    res = 1;
end: free(B); free(keep); return res;
}

static inline double two_to(double x) {                           /* 2^x, -1000 .. 1000 */
    x = x < -1000 ? -1000 : x > 1000 ? 1000 : x; double k = x + 6755399441055744.0; int64_t b; memcpy(&b, &k, 8); double f = (x - (k - 6755399441055744.0)) * 0.693147180559945309417, e;
    b = (int64_t)((uint64_t)(b + 1023) << 52); memcpy(&e, &b, 8);
    double p = 1 + f * (1 + f * (0.5 + f * (1.0 / 6 + f * (1.0 / 24 + f * (1.0 / 120 + f * (1.0 / 720 + f * (1.0 / 5040 + f * (1.0 / 40320 + f * (1.0 / 362880 + f * (1.0 / 3628800 + f * (1.0 / 39916800 + f / 479001600)))))))))));
    return p * e;
}
/* the best mean over the rows of log2((1 - e) 2^S + e 2^broad), over the ns shapes S and the shares e; `more` further rows have the broad one alone, gone: its sum there */
static double fdlw_split(const double *S, int ns, int64_t n, const double *broad, int64_t more, double gone) {
    static const double E[8] = {1e-4, 0.01, 0.03, 0.1, 0.2, 0.3, 0.45, 0.6}; double best = -INFINITY, base = gone, *z = (double *)malloc(sizeof(double) * n); if (!z) return NAN;
    for (int64_t r = 0; r < n; r++) base += broad[r];
    for (int i = 0; i < ns; i++) {
        const double *s = S + i * n; for (int64_t r = 0; r < n; r++) { double x = s[r] - broad[r]; z[r] = two_to(x > 110 ? 110 : x); }
        for (int v = 0; v < 8; v++) {
            double e = E[v], d = 1 - e, a[4] = {1, 1, 1, 1}, sum = (double)more * log2(e); int64_t r = 0;
            while (r < n) {                                       /* products of 8 before the exponent is taken off: 2^110 and 1e-4 leave room */
                int64_t to = r + 32 <= n ? r + 32 : n; for (; r + 4 <= to; r += 4) { a[0] *= e + d * z[r]; a[1] *= e + d * z[r + 1]; a[2] *= e + d * z[r + 2]; a[3] *= e + d * z[r + 3]; }
                for (; r < to; r++) a[0] *= e + d * z[r];
                for (int l = 0; l < 4; l++) { uint64_t b; memcpy(&b, &a[l], 8); sum += (double)((int64_t)(b >> 52) - 1023); b = (b & 0xFFFFFFFFFFFFFull) | 0x3FF0000000000000ull; memcpy(&a[l], &b, 8); }
            }
            sum += log2(a[0]) + log2(a[1]) + log2(a[2]) + log2(a[3]); if (!(sum <= best)) best = sum;
        }
    }
    free(z); return (best + base) / (double)(n + more);
}
API double fdlw_code(const double *S, int ns, int64_t n, const double *broad) { return fdlw_split(S, ns, n, broad, 0, 0); }

/* z = x . B by rotations of the rows of B (k rows of m numbers, stride n) until they stand at right angles: the shortest answer, directions below rcond of the
 * largest left out, as numpy's lstsq. B is used up; V: room for k x k */
static void turned(double *B, int k, int64_t n, int64_t m, const double *z, double rcond, double *x, double *V) {
    for (int i = 0; i < k * k; i++) V[i] = i % (k + 1) == 0;
    for (int sweep = 0; sweep < 40; sweep++) {
        int moved = 0;
        for (int i = 0; i < k; i++) for (int j = i + 1; j < k; j++) {
            double *restrict a = B + i * n, *restrict b = B + j * n, p = dot(a, b, m), u = dot(a, a, m), v = dot(b, b, m); if (!(fabs(p) > 1e-15 * sqrt(u * v)) || p == 0) continue;
            moved = 1; double t = (v - u) / (2 * p); t = (t >= 0 ? 1 : -1) / (fabs(t) + sqrt(1 + t * t)); double c = 1 / sqrt(1 + t * t), d = c * t;
            for (int64_t r = 0; r < m; r++) { double g = a[r], h = b[r]; a[r] = c * g - d * h; b[r] = d * g + c * h; }
            for (int e = 0; e < k; e++) { double g = V[i * k + e], h = V[j * k + e]; V[i * k + e] = c * g - d * h; V[j * k + e] = d * g + c * h; }
        }
        if (!moved) break;
    }
    double top = 0; for (int i = 0; i < k; i++) { double s = sqrt(dot(B + i * n, B + i * n, m)); if (s > top) top = s; x[i] = 0; }
    for (int i = 0; i < k; i++) { double s = dot(B + i * n, B + i * n, m); if (sqrt(s) > rcond * top) { double t = dot(B + i * n, z, m) / s; for (int e = 0; e < k; e++) x[e] += t * V[i * k + e]; } }
}
/* least squares z = x . B on the rows with on[r]; Q: room for (nb + 1) x n. 0: not a number */
static int plainls(int nb, int64_t n, const double *B, const double *z, const uint8_t *on, double *Q, double *x) {
    static _Thread_local double R[132][132], V[132 * 132]; int64_t m = 0; double *t = Q + (int64_t)nb * n;
    for (int64_t r = 0; r < n; r++) if (on[r]) { for (int e = 0; e < nb; e++) Q[e * n + m] = B[e * n + r]; t[m++] = z[r]; }
    for (int e = 0; e < nb; e++) {
        double *b = Q + e * n, v = dot(b, b, m);
        for (int pass = 0; pass < 2; pass++) for (int o = 0; o < e; o++) { const double *h = Q + o * n; double d = dot(h, b, m); R[o][e] = pass ? R[o][e] + d : d; for (int64_t r = 0; r < m; r++) b[r] -= d * h[r]; }
        double w = dot(b, b, m); if (!(w > 1e-15 * v) || !(v > 0)) {
            m = 0; for (int64_t r = 0; r < n; r++) if (on[r]) { for (int i = 0; i < nb; i++) Q[i * n + m] = B[i * n + r]; t[m++] = z[r]; }
            turned(Q, nb, n, m, t, 1e-10, x, V); for (int i = 0; i < nb; i++) if (!(x[i] - x[i] == 0)) return 0;
            return 1;
        }
        w = sqrt(w); R[e][e] = w; for (int64_t r = 0; r < m; r++) b[r] /= w;
        x[e] = dot(b, t, m); for (int64_t r = 0; r < m; r++) t[r] -= x[e] * b[r];
    }
    for (int e = nb - 1; e >= 0; e--) { for (int o = e + 1; o < nb; o++) x[e] -= R[e][o] * x[o]; x[e] /= R[e][e]; if (!(x[e] - x[e] == 0)) return 0; }
    return 1;
}
/* two densities of misses e with the error f (ls: its log2): normal and two-sided exponential; j is added, top is the cut, idx: where the rows belong */
static void bell(const double *e, const double *f, const double *lf, double a, double la, const double *j, const double *top, int64_t n, double *p, double *q) {
    double i = 1 / a, c0 = la + 1.3257480647361593, c1 = la + 0.5;
    for (int64_t r = 0; r < n; r++) { double z = fabs(e[r]) / f[r] * i, s = j[r] - lf[r], u = s - c0 - 0.5 * z * z * 1.442695, v = s - c1 - z * 2.040279; p[r] = u < top[r] ? u : top[r]; q[r] = v < top[r] ? v : top[r]; }
}

/* Judge.beaten for column k: V m columns x n rows, h the rounding of column k, G its weight in the law, T the allowance, sure the likely miss, R the misses.
 * best: the most bits by which a smooth relation does better (not touched when there are too few rows). -> 1, or 2: ask numpy */
API int64_t fdlw_beaten(int64_t n, int m, int k, int logs, const double *V, const double *h, const double *G, const double *T, const double *sure, const double *R, double own, double part, double weight, double *best) {
    if (m > 130 || n < 2) return 2;
    int most = (m - 1 <= 3 ? (m - 1) + (m - 1) * m / 2 : m - 1) + 1; double *mem = (double *)malloc(sizeof(double) * n * (18 + 12 + 2 * most + m + 2)); uint8_t *on = (uint8_t *)malloc(2 * n), *use = on + n; int64_t res = 2; if (!mem || !on) { free(mem); free(on); return 2; }
    double *S = mem, *broad = S + 18 * n, *top = broad + n, *j = top + n, *s = j + n, *f = s + n, *lf = f + n, *tp = lf + n, *e = tp + n, *jac = e + n, *y0 = jac + n, *bc = y0 + n, *one = bc + n, *B = one + n, *Q = B + most * n, *W = Q + (most + 1) * n; const double *y = V + k * n;
    double mean = 0, sd = 0, mid, far = 0; for (int64_t r = 0; r < n; r++) mean += y[r]; mean /= (double)n; for (int64_t r = 0; r < n; r++) sd += (y[r] - mean) * (y[r] - mean); sd = sqrt(sd / (double)n); if (!(sd > 0)) sd = 1;
    memcpy(s, y, sizeof(double) * n); mid = quant(s, n, 0.5); for (int64_t r = 0; r < n; r++) far += fabs(y[r] - mid); far = far / (double)n + 1e-300;
    { double a = log2(2 * far), b = -40 - log2(sd), cut = 1e-12 * sd; for (int64_t r = 0; r < n; r++) { double v = -fabs(y[r] - mid) / far * 1.442695 - a, u = 2 * h[r]; broad[r] = v > b ? v : b; top[r] = -log2(u > cut ? u : cut); j[r] = log2(G[r]); one[r] = 1; } }
    int ns = 0; for (int64_t r = 0; r < n; r++) { double v = fabs(R[r]) <= T[r] ? -log2(2 * T[r]) : -1e3; v += j[r]; S[r] = v < top[r] ? v : top[r]; } ns = 1;
    static const double A[4] = {0.7, 1.0, 1.5, 2.5};
    for (int a = 0; a < 5; a++) for (int o = 0; o < (a < 4 ? 2 : 1); o++) {
        double c = a < 4 && o ? (A[a] * part < 1 ? A[a] * part : 1) : 1; for (int64_t r = 0; r < n; r++) { double v = a == 4 ? sure[r] : o ? c * sure[r] : A[a] * own < sure[r] ? A[a] * own : sure[r], b = 1e-12 * sd * G[r]; if (a < 4 && v < b) v = b; f[r] = v; lf[r] = log2(v); }
        bell(R, f, lf, 1, 0, j, top, n, S + ns * n, a == 4 ? s : S + (ns + 1) * n); ns += a == 4 ? 1 : 2;
    }
    double law = fdlw_code(S, ns, n, broad); if (law != law) goto end;
    for (int space = 0; space < (logs ? 2 : 1); space++) {
        int64_t N = 0; for (int64_t r = 0; r < n; r++) { int ok = 1; if (space) for (int i = 0; i < m; i++) ok &= V[i * n + r] != 0; on[r] = (uint8_t)ok; }
        for (int64_t r = 0; r < n; r++) if (on[r]) { double a = fabs(y[r]), t = T[r] / G[r]; if (t < 1e-300) t = 1e-300; if (space) t /= a; jac[N] = space ? -log2(a) : 0; f[N] = t; lf[N] = log2(t); tp[N] = top[r]; bc[N] = broad[r]; y0[N] = space ? log(a) : y[r]; int c = 0; for (int i = 0; i < m; i++) if (i != k) { double v = V[i * n + r]; W[c++ * n + N] = space ? log(fabs(v)) : v; } N++; }
        double gone = 0; for (int64_t r = 0; r < n; r++) if (!on[r]) gone += broad[r];                       /* rows left out: the broad density alone, its share is added below */
        if (N < 2) continue;
        for (int bent = 0; bent < (m - 1 <= 3 ? 2 : 1); bent++) {
            int o = m - 1, nb = 0; int want = o + (bent ? o * (o + 1) / 2 : 0) + 1; if (want * 2 > N || (bent && (int64_t)want * 4 > n)) continue;
            for (int i = 0; i < o; i++, nb++) { const double *w = W + i * n; double *b = B + nb * n, a = 0, v = 0; for (int64_t r = 0; r < N; r++) a += w[r]; a /= (double)N; for (int64_t r = 0; r < N; r++) { b[r] = w[r] - a; v += b[r] * b[r]; } v = sqrt(v / (double)N); if (v < 1e-300) v = 1e-300; for (int64_t r = 0; r < N; r++) b[r] /= v; }
            if (bent) for (int i = 0; i < o; i++) for (int l = i; l < o; l++, nb++) for (int64_t r = 0; r < N; r++) B[nb * n + r] = B[i * n + r] * B[l * n + r];
            for (int64_t r = 0; r < N; r++) { B[nb * n + r] = 1; use[r] = 1; } nb++;
            double x[132], med = 0; int64_t cnt = N;
            for (int it = 0; it < 3; it++) {
                if (!plainls(nb, n, B, y0, use, Q, x)) goto end;
                for (int64_t r = 0; r < N; r++) e[r] = y0[r];
                for (int i = 0; i < nb; i++) { const double *b = B + i * n; for (int64_t r = 0; r < N; r++) e[r] -= x[i] * b[r]; }
                for (int64_t r = 0; r < N; r++) s[r] = fabs(e[r]);
                med = quant(s, N, 0.5); double lim = 6 * med > 1e-300 ? 6 * med : 1e-300; cnt = 0; for (int64_t r = 0; r < N; r++) { use[r] = fabs(e[r]) <= lim; cnt += use[r]; }
                if (cnt < nb + 5) { memset(use, 1, N); cnt = N; }
            }
            double size = 1.4826 * med * (double)cnt / (double)(cnt - nb > 1 ? cnt - nb : 1), low = 1e-12 * (space ? 1 : sd), w; if (size < low) size = low; size += 1e-300;
            for (int64_t r = 0; r < N; r++) s[r] = fabs(e[r]) / f[r]; w = quant(s, N, 0.5) * 1.4826 + 1e-9;
            for (int64_t r = 0; r < N; r++) s[r] = 0;
            for (int a = 0; a < 4; a++) { bell(e, one, s, A[a] * size, log2(A[a] * size), jac, tp, N, S + 4 * a * N, S + (4 * a + 1) * N); bell(e, f, lf, A[a] * w, log2(A[a] * w), jac, tp, N, S + (4 * a + 2) * N, S + (4 * a + 3) * N); }
            double got = fdlw_split(S, 16, N, bc, n - N, gone), price = 0; if (got != got) goto end;
            for (int i = 0; i < nb; i++) price += log2(1 + fabs(x[i]) * sqrt((double)n) / size);
            got = weight * (got - law) - price; if (got > *best) *best = got;
        }
    }
    res = 1;
end: free(mem); free(on); return res;
}

/* the fewest decimals (-12 .. 12) with which each number y >= 0 was printed, 99: it was not. sp: the spacing of the numbers there; it may be off by k of them */
API void fdlw_own(int64_t n, const double *y, const double *sp, double k, int8_t *out) {
    static const double P[13] = {1, 1e1, 1e2, 1e3, 1e4, 1e5, 1e6, 1e7, 1e8, 1e9, 1e10, 1e11, 1e12}, N[13] = {1, 1e-1, 1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8, 1e-9, 1e-10, 1e-11, 1e-12};
    for (int64_t r = 0; r < n; r++) {
        out[r] = 99;
        for (int d = -12; d <= 12; d++) {
            if (d > 0 && !(N[d] > 8 * sp[r])) break;              /* finer steps are no longer seen */
            double v = d >= 0 ? rint(y[r] * P[d]) / P[d] : rint(y[r] / P[-d]) * P[-d]; if (fabs(v - y[r]) <= k * sp[r] && (d >= 0 ? N[d] : P[-d]) > 8 * sp[r]) { out[r] = (int8_t)d; break; }
        }
    }
}

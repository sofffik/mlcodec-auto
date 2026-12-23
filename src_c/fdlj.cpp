/* The judge of the law search, whole, on threads of its own. _engine.py holds the same steps in Python (slower, one at a time) with the reasons
 * for each; the names here are the names there. Includes the screen, fdlw.c, so that one library has all.
 * Copyright (c) 2026 Sofia Budman. PolyForm Noncommercial 1.0.0; any commercial use needs a written licence (LICENSE.md). */
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#define restrict __restrict
#define _Thread_local thread_local
extern "C" {
#include "fdlw.c"
}
using std::vector; using std::max; using std::min;
typedef vector<double> vec; typedef int64_t i64;
static const double EPS = 1e-9, SURE = 10.0, PI = 3.14159265358979323846, NaN = NAN;
static inline bool fin(double x) { return x - x == 0; }
static bool finite(const vec &v) { for (double x : v) if (!fin(x)) return false; return true; }

struct Rng {                                                     /* xoshiro256++ */
    uint64_t s[4];
    explicit Rng(uint64_t x) { for (auto &v : s) { x += 0x9E3779B97F4A7C15ull; uint64_t z = x; z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9ull; z = (z ^ z >> 27) * 0x94D049BB133111EBull; v = z ^ z >> 31; } }
    uint64_t next() { auto rot = [](uint64_t x, int k) { return x << k | x >> (64 - k); }; uint64_t r = rot(s[0] + s[3], 23) + s[0], t = s[1] << 17; s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]; s[2] ^= t; s[3] = rot(s[3], 45); return r; }
    uint32_t below(uint32_t n) { return (uint32_t)((next() >> 32) * n >> 32); }
    vector<int> order(int n) { vector<int> a(n); for (int i = 0; i < n; i++) a[i] = i; for (int i = n - 1; i > 0; i--) std::swap(a[i], a[below(i + 1)]); return a; }
    vector<int> some(int n, int k, bool sorted) { auto a = order(n); a.resize(k); if (sorted) std::sort(a.begin(), a.end()); return a; }
    vector<int> other(int n) { auto a = order(n); vector<int> b(n); for (int i = 0; i < n; i++) b[a[i]] = a[(i + n - 1) % n]; return b; }      /* no row keeps its place */
};

static double median(vec z) { return z.empty() ? NaN : quant(z.data(), (i64)z.size(), 0.5); }
static double quantile(vec z, double q) { return z.empty() ? NaN : quant(z.data(), (i64)z.size(), q); }
static double sdev(const double *x, i64 n) { double m = 0, v = 0; for (i64 i = 0; i < n; i++) m += x[i]; m /= (double)n; for (i64 i = 0; i < n; i++) v += (x[i] - m) * (x[i] - m); return sqrt(v / (double)n); }

/* ---------------- numbers and what they cost ---------------- */
static const double L10 = 2.302585092994045684, SPECIAL[6] = {PI, 180 / PI, 2.302585092994045684, 1 / 2.302585092994045684, 0.693147180559945309, 1 / 0.693147180559945309};
static int digits(double x) {                                     /* of %.10g, without the zeros at both ends */
    char b[40]; snprintf(b, sizeof b, "%.10g", fabs(x)); std::string d; for (char *p = b; *p && *p != 'e'; p++) if (*p >= '0' && *p <= '9') d += *p;
    size_t i = d.find_first_not_of('0'), j = d.find_last_not_of('0'); return i == std::string::npos ? 0 : (int)(j - i + 1) == 1 && d[i] == '1' ? -1 : (int)(j - i + 1);
}
static double bits_of(double x) {
    if (!fin(x)) return 1e9;
    if (x == 0) return 0;
    x = fabs(x); int d = digits(x); double cost = d < 0 ? 1 : 1 + 3.32 * d;
    if (cost > 8) for (int k = 0; k < 7; k++) {
        double u = k ? SPECIAL[k - 1] : 1, v = x / u; if (!(v < 4096.5)) continue;
        for (int q = 1; q <= 64; q++) { double p = nearbyint(v * q); if (p >= 1 && p < 4096 && fabs(p / q * u - x) <= 1e-9 * x) { cost = min(cost, (k ? 13.0 : 3.0) + 1.66 * log2(p) + 1.66 * log2(q)); break; } }
    }
    return cost + 2 * max(0.0, log2(1 + fabs(log10(x))) - 2);
}
static double cut(double x, int d) { char b[40]; snprintf(b, sizeof b, "%.*g", d, x); return strtod(b, 0); }

/* the fraction with the smallest denominator in [lo, hi], 0 < lo; false when it is above most. In doubles: the interval is wider than their last digits in all that matters,
 * and the caller checks nothing with it that a last digit could change */
static bool plain_fraction(double lo, double hi, int most, double *num, double *den) {
    if (lo <= 0 && hi >= 0) { *num = 0; *den = 1; return true; }
    if (hi < 0) { bool ok = plain_fraction(-hi, -lo, most, num, den); *num = -*num; return ok; }
    for (int q = 1; q <= most; q++) { double p = ceil(lo * q), r; if (p / q < lo) p += 1; else if (p >= 1 && (p - 1) / q >= lo) p -= 1; r = p / q; if (r <= hi) { *num = p; *den = q; return true; } }
    return false;
}
static vec shorts(double x, double err) {                         /* the simplest numbers within err of x, cheapest first */
    if (!(err > 0)) return {x};
    vec out; if (fabs(x) <= err) return {0.0};
    double p, q; if (plain_fraction(x - err, x + err, 64, &p, &q)) out.push_back(p / q);
    double dec = NaN; for (int d = 1; d < 10; d++) { double v = cut(x, d); if (fabs(v - x) <= err) { dec = v; break; } }
    for (double u : SPECIAL) if ((fabs(x) - err) / u <= 12 && plain_fraction((x - err) / u, (x + err) / u, 12, &p, &q) && fabs(p) > 0 && fabs(p) <= 12) out.push_back(p / q * u);
    if (dec == dec) { int d = digits(dec); out.insert(d <= 4 ? out.begin() : out.end(), dec); }
    vector<std::pair<double, double>> z; for (double v : out) z.push_back({bits_of(v), v});
    std::stable_sort(z.begin(), z.end(), [](auto &a, auto &b) { return a.first < b.first; }); for (size_t i = 0; i < z.size(); i++) out[i] = z[i].second; return out;
}

/* ---------------- least squares ---------------- */
/* z = x . B; B: k rows of n. err (or 0): sqrt of the diagonal of (B B')^-1, not a number when the rows depend on each other */
static vec least(const vec &B, int k, i64 n, const double *z, double rcond, vec *err = nullptr) {
    vec x(k, NaN); if (err) err->assign(k, NaN);
    if (n < 1) return x;
    double bad = 0; for (double v : B) bad += v - v; for (i64 r = 0; r < n; r++) bad += z[r] - z[r]; if (bad != 0) return x;
    vec Q = B, R(k * k, 0.0), t(z, z + n); bool good = n >= k;
    for (int e = 0; e < k && good; e++) {
        double *b = &Q[e * n], v = dot(b, b, n);
        for (int pass = 0; pass < 2; pass++) for (int o = 0; o < e; o++) { double d = dot(&Q[o * n], b, n); R[o * k + e] += d; const double *h = &Q[o * n]; for (i64 r = 0; r < n; r++) b[r] -= d * h[r]; }
        double w = dot(b, b, n); if (!(w > max(1e-20, 100 * rcond * rcond) * v) || !(v > 0)) { good = false; break; }
        w = sqrt(w); R[e * k + e] = w; for (i64 r = 0; r < n; r++) b[r] /= w; x[e] = dot(b, t.data(), n); for (i64 r = 0; r < n; r++) t[r] -= x[e] * b[r];
    }
    if (!good) { Q = B; vec V(k * k); turned(Q.data(), k, n, n, z, rcond, x.data(), V.data()); return x; }
    for (int e = k - 1; e >= 0; e--) { for (int o = e + 1; o < k; o++) x[e] -= R[e * k + o] * x[o]; x[e] /= R[e * k + e]; }
    if (err) for (int i = 0; i < k; i++) { vec g(k, 0.0); double s = 0; for (int e = i; e < k; e++) { double v = e == i; for (int o = i; o < e; o++) v -= g[o] * R[o * k + e]; g[e] = v / R[e * k + e]; s += g[e] * g[e]; } (*err)[i] = sqrt(s); }
    return x;
}

/* ---------------- the table and its atoms ---------------- */
enum { ID, LOG, SQ, INV, ISQ, SQRT, EXP, SIN, COS, LSIN, LCOS, LTAN, LSINH, NF };
static bool is_log(int m) { return m == LOG || m >= LSIN; }
struct Atom { int n, i[2], m[2]; bool operator==(const Atom &o) const { return n == o.n && i[0] == o.i[0] && m[0] == o.m[0] && (n < 2 || (i[1] == o.i[1] && m[1] == o.m[1])); } };
typedef vector<Atom> Atoms;

struct Found { bool yes = false; vec c; double c0 = 0, wide = 1, share = 0, bits = 0, cost = 0; int level = 0, target = 0, rows = 0; Atoms atoms; };

static bool ahead(double share, double cost, const Found &g) { return share > g.share + 0.005 || (share >= g.share - 0.005 && cost < g.cost); }      /* more rows win, the shorter law when they are about as many */

struct Table {
    int K; i64 n; const double *V, *H; vector<uint8_t> whole, neg, round; vec fine, unit; std::unique_ptr<std::once_flag[]> once; vector<vec> val, der;
    Table(int K, i64 n, const double *V, const double *H, const uint8_t *w, const uint8_t *g, const double *f, const double *u) : K(K), n(n), V(V), H(H), whole(w, w + K), neg(g, g + K), fine(f, f + K), unit(u, u + K), once(new std::once_flag[K * NF]), val(K * NF), der(K * NF) {
        for (int i = 0; i < K; i++) {                             /* printed with one or two significant digits, or exact and round by nature: _round() in _engine.py */
            double lo = INFINITY, hi = 0, least = INFINITY; for (i64 r = 0; r < n; r++) { double v = V[i * n + r], h = H[i * n + r]; if (std::isfinite(v) && v != 0) { lo = min(lo, h); hi = max(hi, h); least = min(least, h / fabs(v)); } }
            round.push_back(hi > 0 && hi > 1.5 * lo && least >= 0.0049);
        }
    }
    int one(int i, int m) {                                       /* a column under a function and the derivative, not a number where either is not or a logarithm says nothing */
        int at = i * NF + m; std::call_once(once[at], [&] {
            vec y(n), g(n); const double *v = V + i * n, *h = H + i * n; double u = m >= SIN && m <= LTAN ? unit[i] : 1;
            for (i64 r = 0; r < n; r++) {
                double x = v[r] * u, a, b;
                switch (m) {
                    case ID: a = x; b = 1; break; case LOG: a = log(fabs(x)); b = 1 / x; break; case SQ: a = x * x; b = 2 * x; break; case INV: a = 1 / x; b = -1 / (x * x); break;
                    case ISQ: a = 1 / (x * x); b = -2 / (x * x * x); break; case SQRT: a = sqrt(x); b = 0.5 / a; break; case EXP: a = b = exp(x); break; case SIN: a = sin(x); b = cos(x); break;
                    case COS: a = cos(x); b = -sin(x); break; case LSIN: a = log(fabs(sin(x))); b = 1 / tan(x); break; case LCOS: a = log(fabs(cos(x))); b = -tan(x); break;
                    case LTAN: a = log(fabs(tan(x))); b = 2 / sin(2 * x); break; default: a = log(fabs(sinh(x))); b = 1 / tanh(x);
                }
                b *= u; if (!fin(a) || !fin(b) || (is_log(m) && fabs(b) * h[r] > 0.2)) a = b = NaN;
                y[r] = a; g[r] = b;
            }
            val[at] = std::move(y); der[at] = std::move(g);
        }); return at;
    }
};

/* ---------------- shapes of misses ---------------- */
static const double EDGE[11] = {0, 1.0001, 1.5, 2, 3, 5, 9, 17, 33, 65, 1e300};
struct Shapes {
    double S[46][10], X[106]; Shapes() {
        for (int b = 0; b < 10; b++) S[0][b] = b == 0;
        int k = 1; for (int j = 0; j < 15; j++) { double a = 0.577 * pow(2, j / 2.0); for (int c = 0; c < 3; c++, k++) for (int b = 0; b < 10; b++) {
            auto f = [&](double x) { return c == 0 ? erf(min(x, 40.0) / sqrt(2.0)) : c == 1 ? 2 / PI * atan(x) : 1 - exp(-min(x, 700.0) * sqrt(2.0)); }; S[k][b] = max(f(EDGE[b + 1] / a) - f(EDGE[b] / a), 1e-12); } }
        int m = 0; X[m++] = 1e-9; X[m++] = 1e-4; X[m++] = 1e-3; for (int i = 0; i < 100; i++) X[m++] = 0.005 + 0.99 * i / 99; X[m++] = 0.999; X[m++] = 0.9999; X[m++] = 1 - 1e-9;
    }
};
static const Shapes &shapes() { static const Shapes s; return s; }
static double smooth(const vec &z, const vec &far) {              /* bits by which rounding plus spoiled rows describes the misses better than any smooth error */
    auto &P = shapes(); double n[10] = {0}, q[10], all = 0; for (double &v : q) v = 0.5;
    auto put = [](const vec &z, double *n) { for (double x : z) if (x >= 0 && x <= 1e300) { int b = 0; while (b < 9 && x >= EDGE[b + 1]) b++; n[b]++; } }; put(z, n); put(far, q);
    for (double v : q) all += v; for (double &v : q) v /= all;
    double first = 0, best = -INFINITY; for (int s = 0; s < 46; s++) { double top = -INFINITY; for (double x : P.X) { double t = 0; for (int b = 0; b < 10; b++) if (n[b] > 0) t += n[b] * log2(x * P.S[s][b] + (1 - x) * q[b]); top = max(top, t); } if (!s) first = top; else best = max(best, top); }
    return first - best;
}

/* ---------------- one relation: its atoms on the rows that have them all ---------------- */
struct Rows { vec A, W; vector<int32_t> on; i64 n; };              /* atoms (and for a level what each column's rounding does to them) on some rows */
struct Case {
    Table &T; Atoms atoms; int m, p; vector<int> cols; i64 n = 0; vector<int> row, kind; int kinds = 0; vec A; vector<vec> D; vector<char> has;      /* D[j * p + i]: atom j by column i */
    vector<vec> h, v; bool logs; std::map<std::pair<int, int>, std::unique_ptr<std::pair<Rows, frame>>> frames;

    Case(Table &T, const Atoms &a) : T(T), atoms(a), m((int)a.size()) {
        for (auto &x : a) for (int e = 0; e < x.n; e++) cols.push_back(x.i[e]);
        std::sort(cols.begin(), cols.end()); cols.erase(std::unique(cols.begin(), cols.end()), cols.end()); p = (int)cols.size(); logs = true; for (auto &x : a) logs &= x.n == 1 && is_log(x.m[0]);
        vector<const double *> y(2 * m), g(2 * m); for (int j = 0; j < m; j++) for (int e = 0; e < a[j].n; e++) { int at = T.one(a[j].i[e], a[j].m[e]); y[2 * j + e] = T.val[at].data(); g[2 * j + e] = T.der[at].data(); }
        for (i64 r = 0; r < T.n; r++) {
            bool ok = true; for (int j = 0; j < m && ok; j++) { double u = y[2 * j][r], d = g[2 * j][r]; ok = fin(u) && fin(d); if (ok && a[j].n > 1) { double w = y[2 * j + 1][r], e = g[2 * j + 1][r]; ok = fin(u * w) && fin(d * w) && fin(u * e); } }
            if (ok) row.push_back((int)r);
        }
        vector<uint64_t> code(row.size()); for (size_t q = 0; q < row.size(); q++) { uint64_t c = 1469598103934665603ull; for (int i : cols) { double x = T.V[i * T.n + row[q]] + 0.0; uint64_t b; memcpy(&b, &x, 8); c = (c ^ b) * 0x9E3779B97F4A7C15ull; c ^= c >> 29; } code[q] = c; }
        vector<int> o(row.size()); for (size_t q = 0; q < o.size(); q++) o[q] = (int)q;
        std::stable_sort(o.begin(), o.end(), [&](int a, int b) { return code[a] < code[b]; }); vector<int> place(o.size()), id(o.size()); int k = 0;
        for (size_t q = 0, at = 0; q < o.size(); q++) { if (!q || code[o[q]] != code[o[q - 1]]) { at = q; k++; } place[o[q]] = (int)(q - at); id[o[q]] = k; }
        int lim = row.size() > 40 ? max<int>(1, (int)(row.size() / 50)) : 1 << 30; vector<int> keep; for (size_t q = 0; q < row.size(); q++) if (place[q] < lim) { keep.push_back(row[q]); kind.push_back(id[q]); }
        kinds = k; row.swap(keep); n = (i64)row.size(); A.resize(m * n); D.assign(m * p, vec()); has.assign(m * p, 0);
        auto pos = [&](int c) { return (int)(std::lower_bound(cols.begin(), cols.end(), c) - cols.begin()); };
        for (int j = 0; j < m; j++) {
            for (int e = 0; e < a[j].n; e++) { int at = j * p + pos(a[j].i[e]); has[at] = 1; D[at].assign(n, 0.0); }
            for (i64 q = 0; q < n; q++) { int r = row[q]; double u = y[2 * j][r]; A[j * n + q] = a[j].n > 1 ? u * y[2 * j + 1][r] : u; }
            for (int e = 0; e < a[j].n; e++) { vec &d = D[j * p + pos(a[j].i[e])]; for (i64 q = 0; q < n; q++) { int r = row[q]; d[q] += g[2 * j + e][r] * (a[j].n > 1 ? y[2 * j + 1 - e][r] : 1); } }
        }
        h.resize(p); v.resize(p); for (int i = 0; i < p; i++) { h[i].resize(n); v[i].resize(n); for (i64 q = 0; q < n; q++) { h[i][q] = T.H[cols[i] * T.n + row[q]]; v[i][q] = T.V[cols[i] * T.n + row[q]]; } }
    }
    bool sharp(int level, int i) const { return level >= 100 ? cols[i] != level / 10 - 10 : level > 10 && T.whole[cols[i]]; }

    /* the allowance on the rows sub (their name: which) */
    const frame *frame_of(int level, int which, const vector<int> *sub) {
        auto &f = frames[{level, which}]; if (f) return &f->second;
        f.reset(new std::pair<Rows, frame>()); Rows &R = f->first; R.n = sub ? (i64)sub->size() : n; R.A.resize(m * R.n); auto at = [&](i64 q) { return sub ? (i64)(*sub)[q] : q; };
        for (int j = 0; j < m; j++) for (i64 q = 0; q < R.n; q++) R.A[j * R.n + q] = A[j * n + at(q)];
        R.on.assign(m * p, 0); int b = 0;
        for (int i = 0; i < p; i++) {
            double fine = T.fine[cols[i]]; if (level % 10 ? sharp(level, i) : !(fine > 0) || T.whole[cols[i]]) continue;
            for (int j = 0; j < m; j++) if (has[j * p + i]) { R.on[i * m + j] = ++b; for (i64 q = 0; q < R.n; q++) { i64 r = at(q); R.W.push_back(D[j * p + i][r] * (level % 10 ? h[i][r] : fine * fabs(v[i][r]))); } }
        }
        bool bare = level % 10 == 0; f->second = frame{R.n, m, p, !b ? 0 : bare || level % 10 == 2 ? 2 : 1, 0, EPS, bare || level > 10 ? 1.0 : 1e-4, bare ? 1.0 : 1.0001, 1.0, R.A.data(), R.W.data(), R.on.data()}; return &f->second;
    }
    vec allow_all(const vec &c, int level) {
        frame F = *frame_of(level, 0, nullptr); bool counts = level % 10 == 0 || level > 10; for (int i : cols) counts &= T.whole[i] != 0; for (auto &x : atoms) for (int e = 0; e < x.n; e++) counts &= x.m[e] == ID || x.m[e] == SQ; for (double x : c) counts &= x == rint(x) && fabs(x) < 1e6;
        if (counts) F.eps = 1e-16;                                /* sums of whole numbers are exact, however large */
        vec o(n), g(2 * n + 1); allow(&F, c.data(), o.data(), g.data()); return o;
    }
    vec miss(const vec &c, double c0) const { vec R(n, c0); for (int j = 0; j < m; j++) { const double *a = &A[j * n]; double x = c[j]; for (i64 q = 0; q < n; q++) R[q] += x * a[q]; } return R; }
    /* what the rounding of column i does to the law, on the rows sub */
    vec alone(const vec &c, int i, const vector<int> &sub) const { vec o(sub.size()); for (size_t q = 0; q < sub.size(); q++) { i64 r = sub[q]; double t = 0; for (int j = 0; j < m; j++) if (has[j * p + i]) t += c[j] * D[j * p + i][r]; o[q] = h[i][r] * fabs(t); } return o; }

    std::pair<double, double> beaten(const vec &c, double c0, int level, double wide = 1) {
        vector<int> q; if (n <= 1500) { q.resize(n); for (i64 i = 0; i < n; i++) q[i] = (int)i; } else q = Rng(9).some((int)n, 1500, true);
        i64 k = (i64)q.size(); bool unit = c0 == 0; for (double x : c) unit &= fabs(x) == 1;
        double worst = unit ? -1e9 : 1e9, best = -INFINITY; vec R0 = miss(c, c0), T0 = allow_all(c, level), R(k), t(k), V(p * k), G(p * k), sure(k), a(k), b(k); vector<vec> hk(p, vec(k));
        for (i64 r = 0; r < k; r++) { R[r] = R0[q[r]]; t[r] = T0[q[r]] * wide; }
        double all = 0; for (i64 r = 0; r < k; r++) { bool on = true; double s2 = 0, top = 0; for (int i = 0; i < p; i++) { double g = 0; for (int j = 0; j < m; j++) if (has[j * p + i]) g += c[j] * D[j * p + i][q[r]]; g = fabs(g) + 1e-300; G[i * k + r] = g; V[i * k + r] = v[i][q[r]]; on &= v[i][q[r]] != 0; hk[i][r] = h[i][q[r]]; double u = sharp(level, i) ? 0 : hk[i][r] * g; s2 += u * u; top = max(top, u); }
            all += on; sure[r] = max(level % 10 == 2 ? sqrt(s2 / 3) : top / 1.732, 0.3 * t[r] / wide) * wide; a[r] = fabs(R[r]); b[r] = a[r] / sure[r]; }
        double own = 1.4826 * median(a) + 1e-300, part = 1.4826 * median(b) + 1e-9, weight = (double)k * ((double)kinds_now() / (double)n);
        for (int i = 0; i < p; i++) { double one = -INFINITY; fdlw_beaten(k, p, i, all / (double)k > 0.95, V.data(), hk[i].data(), &G[i * k], t.data(), sure.data(), R.data(), own, part, weight, &one); best = max(best, one); }
        return {best > -INFINITY ? best : worst, weight};
    }
    int kinds_kept = -1; int kinds_now() { if (kinds_kept < 0) { vector<char> u(kinds + 1, 0); kinds_kept = 0; for (int x : kind) if (!u[x]) { u[x] = 1; kinds_kept++; } } return kinds_kept; }

    /* bits before the costs (< 0: no law) and share; wide 0: the misses must look like rounding, else they are so many roundings wide */
    std::pair<double, double> score(const vec &c, double c0, int level, double wide = 0) {
        if (n < 10) return {-1, 0};
        Rng g(7); vec R = miss(c, c0), t = allow_all(c, level), z(n); vector<char> ok(n); double s = 0; if (wide) for (double &x : t) x *= wide;
        for (i64 r = 0; r < n; r++) { z[r] = fabs(R[r]) / t[r]; ok[r] = z[r] <= 1; s += ok[r]; } double cnt = s; s /= (double)n; if (s < 0.4) return {-1, s};
        vector<char> u(kinds + 1, 0); double diff = 0; for (i64 r = 0; r < n; r++) if (ok[r] && !u[kind[r]]) { u[kind[r]] = 1; diff++; } double eff = min((double)n, diff / s); if (eff * s < 8) return {-1, s};
        if (!wide) { int big = 0; double top = -1; for (int j = 0; j < m; j++) { double x = fabs(c[j]) * sdev(&A[j * n], n); if (x > top) { top = x; big = j; } } auto o = g.other((int)n); vec far(n); const double *a = &A[big * n]; for (i64 r = 0; r < n; r++) far[r] = fabs(R[r] - c[big] * a[r] + c[big] * a[o[r]]) / t[r]; if (smooth(z, far) < 0) return {-1, s}; }
        if (!wide && s < 0.8) {                                   /* many misses, and nearly all of them small: that is noise, not a law with exceptions */
            int big = 0; double top = -1, near = 0, far = 0; for (int j = 0; j < m; j++) { double x = fabs(c[j]) * sdev(&A[j * n], n); if (x > top) { top = x; big = j; } } auto o = Rng(7).other((int)n); const double *a = &A[big * n]; vec w = allow_all(c, 2);
            for (i64 r = 0; r < n; r++) { near += !ok[r] && fabs(R[r]) <= 3 * w[r]; far += fabs(R[r] - c[big] * a[r] + c[big] * a[o[r]]) <= 3 * w[r]; } if (near > 0.8 * ((double)n - cnt) && far < 0.4 * (double)n) return {-1, s};
        }
        if (!wide && level % 10) {                                /* misses that rounding allows but does not make: a + b + 1 or a + b - 1 in whole numbers, never a + b */
            double sum = 0, up = 0, down = 0, one = 0, two = 0; for (i64 r = 0; r < n; r++) if (ok[r]) {
                double s2 = 0, top = 0; for (int i = 0; i < p; i++) if (!sharp(level, i)) { double g = 0; for (int j = 0; j < m; j++) if (has[j * p + i]) g += c[j] * D[j * p + i][r]; g = fabs(g) * h[i][r]; s2 += g * g; top = max(top, g); }
                double like = max(level % 10 == 2 ? sqrt(s2 / 3) : top / 1.732, 0.3 * t[r]); sum += R[r] / like * (R[r] / like); one += R[r]; two += R[r] * R[r]; up += R[r] > 1.5 * top; down += R[r] < -1.5 * top;
            }
            if (sqrt(sum / cnt) > 1.4 + 1.5 / sqrt(cnt)) return {-1, s};
            if (max(up, down) >= 0.8 * (up + down) && fabs(up - down) > 2.6 * sqrt(up + down) && fabs(one) > 2.6 * sqrt(two)) return {-1, s};      /* more than one rounding can do, and always to the same side: a small column is missing */
            bool lies = c0 != rint(c0) || sum / cnt < min(0.45, 1 - 4 / sqrt(cnt)); for (auto &x : atoms) lies &= x.n == 1 && x.m[0] == ID; for (double x : c) lies &= x == rint(x); for (int i : cols) lies &= T.whole[i] != 0;
            if (lies) return {-1, s};                             /* a sum of whole numbers has a whole constant; and too many rows without any miss: these numbers were not rounded, the misses are real */
        }
        double low = INFINITY, q = min(s, 1 - 0.25 / (double)n); vector<int> use; for (i64 r = 0; r < n && use.size() < 3000; r++) if (cnt <= 12 || ok[r]) use.push_back((int)r);
        i64 nu = (i64)use.size(); int turns = n > 2000 ? 2 : 6;
        for (int i = 0; i < p; i++) {
            vector<int> rest; vec M(n, 0.0), e; double pr = 0; for (int j = 0; j < m; j++) if (has[j * p + i]) { const double *a = &A[j * n]; for (i64 r = 0; r < n; r++) M[r] += c[j] * a[r]; } else rest.push_back(j);
            for (int out = 0; out < max(1, (int)rest.size()); out++) {      /* the column follows all the others but one, roughly */
                vector<int> in; for (int l = 0; l < (int)rest.size(); l++) if (l != out) in.push_back(rest[l]);
                e = M;
                if (!in.empty()) {
                    int k = (int)in.size() + 1; vec B(k * nu), y(nu), top(k, 1.0); for (int l = 0; l + 1 < k; l++) { const double *a = &A[in[l] * n]; double w = 0; for (i64 r = 0; r < n; r++) w = max(w, fabs(a[r])); top[l] = w ? w : 1; for (i64 r = 0; r < nu; r++) B[l * nu + r] = a[use[r]] / top[l]; }
                    for (i64 r = 0; r < nu; r++) { B[(k - 1) * nu + r] = 1; y[r] = M[use[r]]; } vec x = least(B, k, nu, y.data(), 1e-10);
                    for (int l = 0; l + 1 < k; l++) { const double *a = &A[in[l] * n]; double w = x[l] / top[l]; for (i64 r = 0; r < n; r++) e[r] -= w * a[r]; } for (i64 r = 0; r < n; r++) e[r] -= x[k - 1];
                }
                double hit = 0; for (int w = 0; w < turns; w++) { auto o = g.other((int)n); i64 h1 = 0; for (i64 r = 0; r < n; r++) h1 += fabs(R[r] - e[r] + e[o[r]]) <= t[r]; hit += (double)h1 / (double)n; } pr = max(pr, hit / turns);
            }
            vector<std::pair<double, int>> w(nu); for (i64 r = 0; r < nu; r++) w[r] = {v[i][use[r]], (int)r}; std::sort(w.begin(), w.end()); i64 uniq = 0; for (i64 r = 0; r < nu; r++) uniq += !r || w[r].first != w[r - 1].first;
            if ((double)uniq < 0.2 * (double)nu) {                /* few values, each on many rows: the law fixes one number a value, however many rows repeat it */
                auto o = g.other((int)nu); vec d(nu); for (i64 r = 0; r < nu; r++) d[r] = fabs(e[use[r]] - e[use[o[r]]]); double off = median(d) + 1e-300, sum = 0;
                for (i64 r = 0; r < nu;) { i64 b = r; double tt = 0; for (; b < nu && w[b].first == w[r].first; b++) tt += t[use[w[b].second]]; double many = (double)(b - r); sum += min(40.0, max(0.0, log2(off / (tt / many / sqrt(min(many, 1000.0)) + 1e-300)))); r = b; } low = min(low, sum);
            }
            pr = min(max(pr, 0.25 / (double)n), 1 - 1e-9); low = min(low, q > pr ? eff * (q * log2(q / pr) + (1 - q) * log2((1 - q) / (1 - pr))) : -1.0); if (low <= 0) break;
        }
        return {low, s};
    }
};

/* ---------------- fits in one atom: y = c . others + c0, the constant last ---------------- */
struct Fit {
    const frame F0; frame F; int t, k; i64 n; Fit(const frame *f, int t, double wide = 1) : F0(*f), F(*f), t(t), k(f->m - 1), n(f->n) { F.scale *= wide; }
    const double *x(int i) const { return F.A + (i < t ? i : i + 1) * n; }                                                          /* the i-th other atom */
    const double *y() const { return F.A + t * n; }
    bool both(const vec &c, vec &a, vec &q) const { a.resize(n); q.resize(n); return fdlw_quot(&F, t, c.data(), a.data(), q.data()) > 0; }
    vec tol(const vec &c) const { vec a, q; both(c, a, q); return a; }
    vec left(const vec &c) const { vec e(y(), y() + n); for (int i = 0; i < k; i++) { const double *a = x(i); for (i64 r = 0; r < n; r++) e[r] -= c[i] * a[r]; } for (i64 r = 0; r < n; r++) e[r] -= c[k]; return e; }
    std::pair<double, double> hit(const vec &c) const { double o[2] = {0, 2}; fdlw_hit(&F, t, c.data(), o); return {o[0], o[1]}; }
    double hits(const vec &c) const { if (c.empty()) return 0; vec a, q; both(c, a, q); double s = 0; for (double v : q) s += v <= 1.5; return s / (double)n; }
    vec agree(const vector<char> &fixed, vec c, const vec *start = nullptr) const {                                                  /* empty: no answer */
        bool any = false; for (int i = 0; i <= k; i++) { if (!fixed[i]) { c[i] = 0; any = true; } } if (!any) return c;
        i64 r = fdlw_agree(&F, t, (const uint8_t *)fixed.data(), c.data(), start ? start->data() : nullptr); return r == 1 ? c : r == 2 ? slow(fixed, c, start) : vec();
    }
    vec free_fit(const vec *start = nullptr) const { return agree(vector<char>(k + 1, 0), vec(k + 1, 0.0), start); }
    vec slow(const vector<char> &fixed, vec c, const vec *start) const {                                                             /* the same, for terms that depend on each other */
        vector<int> id; for (int i = 0; i <= k; i++) { if (!fixed[i]) { id.push_back(i); c[i] = 0; } } int f = (int)id.size(); vec z = left(c), a, q; vector<char> keep(n, 1), now(n); if (!both(vec(k + 1, 0.0), a, q)) return {};
        if (start) { if (!both(*start, a, q)) return {}; double lim = max(2.0, 2.5 * quantile(q, 0.6)); for (i64 r = 0; r < n; r++) keep[r] = q[r] <= lim; }
        for (int it = 0; it < 14; it++) {
            i64 m = 0; for (char v : keep) m += v; if (m < f + 2) return {}; double lo = 1e-3 * median(a) + 1e-300; vec B(f * m), w(m), zz(m), u(f, 0.0); i64 e = 0;
            for (i64 r = 0; r < n; r++) if (keep[r]) { w[e] = 1 / max(a[r], lo); zz[e] = z[r] * w[e]; for (int l = 0; l < f; l++) { double b = (id[l] == k ? 1 : x(id[l])[r]) * w[e]; B[l * m + e] = b; u[l] = max(u[l], fabs(b)); } e++; }
            for (int l = 0; l < f; l++) { if (u[l] == 0) u[l] = 1; for (i64 r = 0; r < m; r++) B[l * m + r] /= u[l]; }
            vec s = least(B, f, m, zz.data(), 1e-13); for (int l = 0; l < f; l++) { c[id[l]] = s[l] / u[l]; if (!fin(c[id[l]])) return {}; }
            if (!both(c, a, q)) return {}; double lim = max(1.0, 2.5 * median(q)); bool same = true; for (i64 r = 0; r < n; r++) { now[r] = q[r] <= lim; same &= now[r] == keep[r]; } if (it && same) break; keep = now;
        }
        return c;
    }
    vec sturdy() const {                                          /* from the smallest possible sets of rows, the one most rows come close to */
        Rng g(13); int d = k + 1, nq = (int)min<i64>(n, 400); vec u(d, 1.0); for (int i = 0; i < k; i++) { double w = 0; const double *a = x(i); for (i64 r = 0; r < n; r++) w = max(w, fabs(a[r])); u[i] = w ? w : 1; }
        vector<vec> C; vec M(d * (d + 1)); const double *yy = y();
        for (int e = 0; e < 80; e++) {
            for (int a = 0; a < d; a++) { i64 r = g.below((uint32_t)n); for (int i = 0; i < k; i++) M[a * (d + 1) + i] = x(i)[r] / u[i]; M[a * (d + 1) + k] = 1; M[a * (d + 1) + d] = yy[r]; }
            bool ok = true; double top = 0; vec c(d);
            for (int a = 0; a < d && ok; a++) { int b = a; for (int i = a + 1; i < d; i++) if (fabs(M[i * (d + 1) + a]) > fabs(M[b * (d + 1) + a])) b = i; double w = fabs(M[b * (d + 1) + a]); top = max(top, w); if (!(w > 1e-9 * top)) { ok = false; break; } if (b != a) for (int i = 0; i <= d; i++) std::swap(M[a * (d + 1) + i], M[b * (d + 1) + i]); for (int i = a + 1; i < d; i++) { double z = M[i * (d + 1) + a] / M[a * (d + 1) + a]; for (int l = a; l <= d; l++) M[i * (d + 1) + l] -= z * M[a * (d + 1) + l]; } }
            if (!ok) continue; for (int a = d - 1; a >= 0; a--) { double z = M[a * (d + 1) + d]; for (int i = a + 1; i < d; i++) z -= M[a * (d + 1) + i] * c[i]; c[a] = z / M[a * (d + 1) + a]; } for (int a = 0; a < d; a++) c[a] /= u[a]; if (finite(c)) C.push_back(c);
        }
        if (C.empty()) return {};
        vector<int> q(nq); for (int &r : q) r = (int)g.below((uint32_t)n); vec none = tol(vec(d, 0.0)), bare(nq), yq(nq), P(k * nq), X(k * nq); for (int r = 0; r < nq; r++) { bare[r] = none[q[r]]; yq[r] = yy[q[r]]; }
        for (int i = 0; i < k; i++) { vec c(d, 0.0); c[i] = 1; vec a = tol(c); for (int r = 0; r < nq; r++) { P[i * nq + r] = a[q[r]] - bare[r]; X[i * nq + r] = x(i)[q[r]]; } }
        double best = INFINITY; size_t at = 0; vec e(nq), w(nq);
        for (size_t s = 0; s < C.size(); s++) { for (int r = 0; r < nq; r++) { e[r] = yq[r] - C[s][k]; w[r] = bare[r]; } for (int i = 0; i < k; i++) { double c = C[s][i], b = fabs(c); for (int r = 0; r < nq; r++) { e[r] -= c * X[i * nq + r]; w[r] += b * P[i * nq + r]; } } for (int r = 0; r < nq; r++) e[r] = fabs(e[r]) / w[r]; double z = quant(e.data(), nq, 0.6); if (z < best) { best = z; at = s; } }
        return C[at];
    }
    vec fitted() const { vec c = free_fit(); double a = hits(c); if (a < 0.97) { vec s = sturdy(), d = s.empty() ? vec() : free_fit(&s); if (hits(d) > a) c = d; } return c; }

    vec tidy(vec c, bool logs) const {                            /* simple constants in place of the fitted ones as long as no more rows miss */
        auto h0 = hit(c); double base = h0.first, loss = h0.second, less = min(0.005, max(0.002, 1 - base)), few = 1.5 * (k + 1) / (double)n; vector<char> fixed(k + 1, 0); vec fx(k + 1, 0.0), top(k + 1, 1.0); auto fine = [&](const vec &q, double slack) { if (q.empty()) return false; auto h = hit(q); return h.first >= base - slack && h.second <= (1.03 + few) * loss + 0.002; };
        for (int i = 0; i < k; i++) { double w = 0; const double *a = x(i); for (i64 r = 0; r < n; r++) w = max(w, fabs(a[r])); top[i] = w; }
        auto with = [&](int i, double x) { auto f = fixed; vec z = fx; f[i] = 1; z[i] = x; return agree(f, z); };
        { vec q = with(k, 0.0); if (fine(q, less)) { fixed[k] = 1; fx[k] = 0; c = q; } }
        vector<int> o(k); for (int i = 0; i < k; i++) o[i] = i; { vec c1 = c; std::stable_sort(o.begin(), o.end(), [&](int a, int b) { return fabs(c1[a]) * top[a] > fabs(c1[b]) * top[b]; }); } if (!fixed[k]) o.push_back(k);
        for (int i : o) {
            double t0 = median(tol(c)); bool lg = i == k && logs;
            for (double wide : {300.0, 30.0, 3.0, 0.3, 0.03, 0.003}) {
                double err = wide * t0 / (top[i] ? top[i] : 1) + 4 * fabs(nextafter(c[i], INFINITY) - c[i]); vec X; double most = 0;
                if (lg && fabs(c[k]) < 300) { for (double s : shorts(exp(c[k]), exp(c[k]) * min(err, 0.5))) if (s > 0) X.push_back(log(s)); } else X = shorts(c[i], err);
                for (double v : X) most = max(most, bits_of(lg ? exp(v) : v));
                if (most > 13 && !lg) {                           /* before a rare number: the plain ones that are no longer */
                    for (int d = 1; d < 7; d++) { double v = cut(c[i], d); if (bits_of(v) < most && fabs(v - c[i]) <= err && std::find(X.begin(), X.end(), v) == X.end()) X.push_back(v); }
                    std::stable_sort(X.begin(), X.end(), [](double a, double b) { return bits_of(a) < bits_of(b); });
                }
                for (double v : X) { vec q = with(i, v); if (fine(q, wide > 3 ? 0 : less)) { fixed[i] = 1; fx[i] = v; c = q; break; } }
                if (fixed[i]) break;
            }
        }
        for (int i = 0; i <= k; i++) {                            /* a clearly shorter number may fit a little worse, as long as no more rows miss */
            if ((i == k && logs) || c[i] == 0) continue;
            double now = bits_of(c[i]); vec X; for (int d = 1; d < 8; d++) { double v = cut(c[i], d); if (std::find(X.begin(), X.end(), v) == X.end()) X.push_back(v); } std::stable_sort(X.begin(), X.end(), [](double a, double b) { return bits_of(a) < bits_of(b); });
            for (double v : X) {
                if (v == 0 || bits_of(v) > now - (now < 20 ? 4 : 8)) continue;
                for (int j = 0; j <= k; j++) if (fixed[j]) fx[j] = c[j];
                vec q = with(i, v); bool ok = !q.empty(); for (int j = 0; ok && j < k; j++) ok = q[j] != 0; if (!ok) continue;
                auto h = hit(q); if (h.first >= base - less && h.second <= (1.12 + few) * loss + 0.01) { fixed[i] = 1; fx[i] = v; c = q; break; }
            }
        }
        return c;
    }
};

static double price(const Atoms &a, double x) { bool any = false, all = true; for (auto &t : a) { bool l = t.n == 1 && is_log(t.m[0]); any |= l; all &= l; } return any && !all ? min(bits_of(x), 2 + min(bits_of(x * L10), bits_of(x / L10))) : bits_of(x); }
static double words(const Atoms &a) {
    unsigned s = 0; bool all = true; for (auto &t : a) all &= t.n == 1 && is_log(t.m[0]);
    for (auto &t : a) { for (int e = 0; e < t.n; e++) if (t.m[e] != ID && t.m[e] != LOG) s |= 1u << t.m[e]; if (t.m[0] == LOG && !all) s |= 1u << LOG; } int n = 0; for (; s; s &= s - 1) n++; return log2((double)NF) * n;
}
static double memory(const vec &e0) {                             /* how much wider the errors of fitted numbers are when neighbouring rows miss alike */
    double m = median(e0), x = 0; size_t n = e0.size(); auto sg = [&](double v) { return (double)((v > m) - (v < m)); }; for (size_t i = 1; i < n; i++) x += sg(e0[i]) * sg(e0[i - 1]); x /= (double)(n - 1); x = x > 0 ? sin(x * PI / 2) : 0; return x > 4 / sqrt((double)n) ? sqrt((1 + min(x, 0.999)) / (1 - min(x, 0.999))) : 1;
}
/* bits by which the freely fitted numbers speak for simple ones; M: k terms (the constant last), a: the allowance a row */
static double witness(const vec &M, int k, const vec &y, const vec &a, const vec *c0, double less) {
    i64 n = (i64)y.size(); vec c, e(n); vector<char> keep(n, 1); double w = 0; vec sd;
    auto fit = [&](double s, vec *err) { i64 m = 0; for (char v : keep) m += v; vec B(k * m), z(m), u(k, 0.0); i64 at = 0; for (i64 r = 0; r < n; r++) if (keep[r]) { for (int i = 0; i < k; i++) { double b = M[i * n + r] / (a[r] * s); B[i * m + at] = b; u[i] = max(u[i], fabs(b)); } z[at++] = y[r] / (a[r] * s); }
        for (int i = 0; i < k; i++) { if (u[i] == 0) u[i] = 1; for (i64 r = 0; r < m; r++) B[i * m + r] /= u[i]; } vec x = least(B, k, m, z.data(), 1e-13, err); for (int i = 0; i < k; i++) { x[i] /= u[i]; if (err) (*err)[i] /= u[i]; } return x; };
    auto off = [&] { for (i64 r = 0; r < n; r++) { double t = y[r]; for (int i = 0; i < k; i++) t -= c[i] * M[i * n + r]; e[r] = t / a[r]; } };
    c = c0 ? *c0 : fit(1, nullptr);
    for (int it = 0; it < 4; it++) { off(); vec z(n); for (i64 r = 0; r < n; r++) z[r] = fabs(e[r]); w = 1.4826 * median(z) + 1e-12; i64 m = 0; for (i64 r = 0; r < n; r++) m += keep[r] = z[r] <= 6 * max(w, 1.0); if (m < k + 5) return -1e9; c = fit(1, nullptr); if (!finite(c)) return -1e9; }
    off(); double s2 = 0; i64 m = 0; vec ek; for (i64 r = 0; r < n; r++) if (keep[r]) { s2 += e[r] * e[r]; m++; ek.push_back(e[r]); } double s = max(w, sqrt(s2 / (double)m)); fit(s, &sd); if ((double)m < 0.6 * (double)n || !finite(sd)) return -1e9;
    double g = less * memory(ek), spread = sdev(y.data(), n), sum = 0; if (!(spread > 0)) spread = 1;
    for (int i = 0; i < k; i++) {
        double x = c[i], d = max(sd[i] * g, 1e-300), z = i + 1 < k ? fabs(x) : spread, best = -INFINITY; bool any = false;
        for (double f : {4.0, 40.0, 400.0, 4000.0}) for (double q : shorts(x, f * d)) { any = true; best = max(best, min(40.0, log2(max(max(max(z, fabs(x)), 1e-300) / max(fabs(x - q), d), 1e-300))) - bits_of(q) - (q < 0)); } if (!any) best = 0; sum += i + 1 < k ? best : max(0.0, best);
    }
    return sum;
}
/* part of the misses z that the columns still explain */
static double unexplained(Case &C, const vec &z) {
    int n = (int)C.n, p = C.p; vector<int> q; if (n <= 3000) { q.resize(n); for (int i = 0; i < n; i++) q[i] = i; } else { q = Rng(11).some(n, 3000, true); n = 3000; }
    vec y(n), d(n); for (int r = 0; r < n; r++) y[r] = z[q[r]]; double m = median(y); for (int r = 0; r < n; r++) d[r] = fabs(y[r] - m); double w = 1.4826 * median(d) + 1e-300; for (int r = 0; r < n; r++) y[r] = min(4.0, max(-4.0, (y[r] - m) / w));
    vector<vec> co(p * 5, vec(n)); for (int i = 0; i < p; i++) { vector<int> o(n); for (int r = 0; r < n; r++) o[r] = r; std::stable_sort(o.begin(), o.end(), [&](int a, int b) { return C.v[i][q[a]] < C.v[i][q[b]]; }); for (int r = 0; r < n; r++) for (int k = 1; k < 6; k++) co[i * 5 + k - 1][o[r]] = cos(k * PI * r / n); }
    vec B; for (auto &x : co) B.insert(B.end(), x.begin(), x.end()); for (int a = 0; a < p; a++) for (int b = a + 1; b < p; b++) for (int j = 0; j < 2; j++) for (int k = 0; k < 2; k++) for (int r = 0; r < n; r++) B.push_back(co[a * 5 + j][r] * co[b * 5 + k][r]); B.insert(B.end(), n, 1.0); int k = (int)(B.size() / n);
    if (n < 3 * k) return 1;
    vec x = least(B, k, n, y.data(), 1e-9); double s = 0, v = sdev(y.data(), n); for (int r = 0; r < n; r++) { double e = y[r]; for (int i = 0; i < k; i++) e -= x[i] * B[(i64)i * n + r]; s += e * e; } return 1 - (s / (n - k)) / (v * v * n / (n - 1) + 1e-300);
}
static bool own_form(const Atoms &a) {                            /* not itself one of the ordinary smooth relations, and no column twice */
    vector<int> c; bool id = true, lg = true, two = false; for (auto &t : a) { two |= t.n > 1; for (int e = 0; e < t.n; e++) { c.push_back(t.i[e]); id &= t.m[e] == ID; lg &= t.m[e] == LOG; } } size_t n = c.size(); std::sort(c.begin(), c.end()); c.erase(std::unique(c.begin(), c.end()), c.end()); return c.size() == n && ((!id && !lg) || two);
}

/* ---------------- all ways to write one relation ---------------- */
struct Job {
    Case C; double tried, bar; vector<int> full, few; const vector<int> *sub; int which; std::map<std::pair<int, int>, vec> done; Job(Table &T, const Atoms &a, double tried) : C(T, a), tried(tried), bar(log2(tried + 1)) {
        i64 n = C.n; if (n > 3000) full = Rng(3).some((int)n, 3000, true); else { full.resize(n); for (i64 i = 0; i < n; i++) full[i] = (int)i; } for (size_t i = 0; i < full.size(); i += max<size_t>(1, full.size() / 600)) few.push_back(full[i]); }
    Fit at(int t, int level, double wide = 1) { return Fit(C.frame_of(level, 1, &full), t, wide); }
    const vec &fitted(int t, int level) { auto it = done.find({t, level}); return it != done.end() ? it->second : done[{t, level}] = at(t, level).fitted(); }
    vec whole_of(int t, const vec &c) const { vec f(C.m); for (int j = 0, i = 0; j < C.m; j++) f[j] = j == t ? 1 : -c[i++]; return f; }
    static bool full_of(const vec &c, int k) { for (int i = 0; i < k; i++) if (c[i] == 0) return false; return true; }
    bool skip(int t) const { if (C.atoms[t].n < 2) return false; for (auto &a : C.atoms) if (a.n == 1) return true; return false; }

    bool worth(bool &close) {                                     /* false: no exact law here */
        int m = C.m; close = true; if (C.n < 10) { close = false; return false; }
        if (full.size() > 1500) { Fit F(C.frame_of(2, 2, &few), m - 1); vec c = F.fitted(); if (c.empty()) return false; vec a, q; F.both(c, a, q); double s = 0; for (double v : q) s += v <= 1.8; if (s / (double)q.size() <= 0.35) return false; }
        bool any = false, all = true; for (int i : C.cols) { any |= C.T.whole[i]; all &= C.T.whole[i]; }
        bool rough = false; for (int i : C.cols) rough |= C.T.round[i];
        for (int level : any && !all ? (rough ? vector<int>{0, 12, 2} : vector<int>{12, 2}) : all || rough ? vector<int>{0, 2} : vector<int>{2}) { const vec &c = fitted(m - 1, level); if (!c.empty() && full_of(c, m - 1) && C.score(whole_of(m - 1, c), -c[m - 1], level, 1.5).first >= bar + SURE) return true; }
        return false;
    }
    Found exact() {
        Found best; bool close; if (!worth(close)) return best;
        int m = C.m, k = m - 1; bool any = false, all = true, logs = C.logs; for (int i : C.cols) { any |= C.T.whole[i]; all &= C.T.whole[i]; } vector<int> levels = any && !all ? vector<int>{0, 11, 12, 1, 2} : vector<int>{0, 1, 2}; double wd = words(C.atoms); i64 n = (i64)full.size();
        for (size_t l = 0; l < levels.size(); l++) {              /* grows, when the misses turn out to be the rounding of one column */
            int level = levels[l];
            for (int t = m <= 4 ? 0 : k; t < m; t++) {
                if (skip(t)) continue;
                const vec raw1 = fitted(t, level); Fit F = at(t, level); if (raw1.empty() || F.hits(raw1) < 0.4) continue;
                vec raw = whole_of(t, raw1), c = F.tidy(raw1, logs), f = whole_of(t, c); double raw0 = -raw1[k]; if (!full_of(f, m)) continue;
                if (level) {                                      /* misses far smaller than allowed must be the rounding of one of the columns at least, or they come from elsewhere */
                    vec w, q; F.both(c, w, q); vec r1, yy(n), on; const double *y = F.y(); for (i64 r = 0; r < n; r++) yy[r] = fabs(y[r]); for (double v : q) if (v <= 1) on.push_back(v);
                    if (level < 100 && !on.empty() && quantile(on, 0.98) < 0.25 && median(w) > 1e-9 * median(yy)) {
                        vec e = F.left(raw1); bool one = false;
                        for (int i = 0; i < C.p; i++) { vec g = C.alone(raw, i, full), z; for (i64 r = 0; r < n; r++) if (q[r] <= 1) z.push_back(fabs(e[r]) / (g[r] + 1e-13 * yy[r] + 1e-300)); double x = quantile(z, 0.95); int v = 101 + 10 * C.cols[i]; if (x >= 0.25 && x <= 1.5 && std::find(levels.begin(), levels.end(), v) == levels.end()) levels.push_back(v); }
                        for (int i = 0; i < C.p && !one; i++) { vec g = C.alone(f, i, full), z; for (i64 r = 0; r < n; r++) if (q[r] <= 1) z.push_back(q[r] * w[r] / (g[r] + 1e-13 * yy[r] + 1e-300)); double x = quantile(z, 0.95); one = x >= 0.25 && x <= 1.001; }
                        if (!one) continue;
                    }
                }
                auto s = C.score(f, -c[k], level);
                if (s.first <= 0 && s.second >= 0.4 && level % 10 && !logs && c[k] != 0) {      /* the shortest constant may stand to one side of the misses: once more from their middle */
                    vec R = C.miss(f, -c[k]), t1 = C.allow_all(f, level); double mid = 0, on = 0, two = 0; for (i64 r = 0; r < C.n; r++) if (fabs(R[r]) <= t1[r]) { mid += R[r]; two += R[r] * R[r]; on++; } mid /= on; double near = c[k] + mid, err = sqrt(max(0.0, two / on - mid * mid) / on); c[k] = near;
                    for (int d = 1; d < 16; d++) { double x = cut(near, d); if (fabs(x - near) <= err) { c[k] = x; break; } } s = C.score(f, -c[k], level);
                }
                if (s.first <= 0) continue;
                double cost = bits_of(logs ? exp(c[k]) : c[k]) + wd; for (int i = 0; i < k; i++) cost += price(C.atoms, c[i]) + (c[i] < 0);
                double bits = s.first - cost - bar - log2(5.0 * m); if (!(bits > SURE)) continue;
                if (best.yes && !ahead(s.second, cost, best)) continue;
                auto b = C.beaten(raw, raw0, level); if (b.first + cost > 0.05 * b.second - SURE) continue;      /* a draw is no proof */
                best.yes = true; best.atoms = C.atoms; best.c = f; best.c0 = -c[k]; best.level = level; best.wide = 1; best.target = t; best.share = s.second; best.rows = (int)C.n; best.cost = cost; best.bits = bits;
            }
            if (best.yes && best.share > 0.995 && best.cost <= 4 * m + wd) break;
        }
        return best;
    }
    /* misses wider than the rounding: the numbers in the law are the witness */
    Found noisy() {
        Found best; int m = C.m, k = m - 1; if (C.n < 10 || m > 4) return best;
        i64 n = (i64)full.size(); bool logs = C.logs, form1 = own_form(C.atoms); double least1 = INFINITY; for (int i = 0; i < C.p; i++) { vec z(C.v[i].begin(), C.v[i].begin() + min<i64>(C.n, 4000)); std::sort(z.begin(), z.end()); least1 = min(least1, (double)(std::unique(z.begin(), z.end()) - z.begin())); } double less = sqrt(max(1.0, 0.2 * (double)min<i64>(C.n, 4000) / least1));
        for (int t = 0; t < m; t++) {
            if (skip(t)) continue;
            Fit F = at(t, 2); const double *y = F.y(); vec M(m * n, 1.0); for (int i = 0; i < k; i++) memcpy(&M[i * n], F.x(i), 8 * n);
            if (n > 1500) {                                       /* a first look at some of the rows, with a much lower bar */
                vec c = F.sturdy(); if (c.empty()) continue; vec a, q, a1, y1, q1, M1; F.both(c, a, q); i64 st = n / 750; for (i64 r = 0; r < n; r += st) { a1.push_back(a[r]); y1.push_back(y[r]); q1.push_back(q[r]); } for (int i = 0; i < m; i++) for (i64 r = 0; r < n; r += st) M1.push_back(M[i * n + r]);
                if (!(form1 && quantile(q1, 0.7) < 6) && witness(M1, m, y1, a1, &c, less) < bar - 4) continue;
            }
            const vec c = fitted(t, 2); if (c.empty()) continue;
            vec a, e; F.both(c, a, e); double w = 1.4826 * median(e) + 1e-12, s2 = 0; vector<int> keep; vec ek; for (i64 r = 0; r < n; r++) if (e[r] <= 6 * max(w, 1.0)) { keep.push_back((int)r); ek.push_back(e[r]); s2 += e[r] * e[r]; } i64 nk = (i64)keep.size(); if ((double)nk < 0.6 * (double)n) continue;
            double wide = max(1.0, quantile(ek, 0.98)), s = max(w, sqrt(s2 / (double)nk)); vec B(m * nk), z(nk), u(m, 0.0), sd, yk(nk); for (i64 r = 0; r < nk; r++) { double g = 1 / (a[keep[r]] * s); z[r] = y[keep[r]] * g; yk[r] = y[keep[r]]; for (int i = 0; i < m; i++) { double b = M[i * n + keep[r]] * g; B[i * nk + r] = b; u[i] = max(u[i], fabs(b)); } }
            for (int i = 0; i < m; i++) { if (u[i] == 0) u[i] = 1; for (i64 r = 0; r < nk; r++) B[i * nk + r] /= u[i]; } vec fr = least(B, m, nk, z.data(), 1e-13, &sd); for (int i = 0; i < m; i++) { fr[i] /= u[i]; sd[i] *= less / u[i]; } if (!finite(fr) || !finite(sd)) continue;
            double base = sdev(yk.data(), nk); if (!(base > 0)) base = 1; vec left = F.left(fr); for (i64 r = 0; r < n; r++) left[r] /= a[r]; for (i64 r = 0; r < nk; r++) ek[r] = left[keep[r]]; { double g = memory(ek); for (double &v : sd) v *= g; }
            auto won = [&](double x, double q, double d, double size, bool factor) { return min(40.0, max(-40.0, log2(max(max(max(size, fabs(x)), 1e-300) / max(max(fabs(x - q), d), 1e-300), 1e-300)))) - (factor ? price(C.atoms, q) : bits_of(q)) - (q < 0); };
            vec plain(m); double most = 0; for (int i = 0; i < m; i++) { vec q; for (double f : {4.0, 40.0, 400.0, 4000.0}) for (double v : shorts(fr[i], f * sd[i])) q.push_back(v); if (q.empty()) q.push_back(fr[i]); double top = -INFINITY; for (double v : q) { double g = won(fr[i], v, sd[i], i < k ? fabs(fr[i]) : base, i < k); if (g > top) { top = g; plain[i] = v; } } most += i < k ? top : max(0.0, top); }
            double form = 0; vec raw = whole_of(t, fr);           /* and the form itself speaks, when no ordinary smooth relation comes close and the misses show nothing more to explain */
            if (form1 && wide <= 10 && (double)nk > 0.85 * (double)n && most > 0.3 * bar && most + 25 >= bar + SURE) { auto b = C.beaten(raw, -fr[k], 2, wide); if (-b.first > 40 + 0.1 * b.second) { vec R = C.miss(raw, -fr[k]), T = C.allow_all(raw, 2); for (i64 r = 0; r < C.n; r++) R[r] /= T[r]; if (unexplained(C, R) < 0.15) form = 25; } }
            if (most + form < bar + SURE) continue;               /* not even with the simplest numbers in reach */
            auto off = [&](const vec &c) { vec e = F.left(c); for (i64 r = 0; r < n; r++) e[r] = fabs(e[r]) / a[r]; return median(e); }; double miss = off(fr); vec nw;
            if (full_of(plain, k) && off(plain) <= 1.2 * miss + 0.05) nw = plain; else { vec c1 = at(t, 2, wide).tidy(fr, logs); if (full_of(c1, k) && off(c1) <= 1.2 * miss + 0.05) nw = c1; } if (nw.empty()) continue;
            double k0 = logs && fabs(nw[k]) < 300 ? exp(nw[k]) : nw[k]; for (int d = 1; d < 8; d++) { double q = cut(k0, d); if (q && (!logs || q > 0) && bits_of(q) < bits_of(k0) && fabs((logs ? log(q) : q) - nw[k]) <= 2 * sd[k]) { nw[k] = logs ? log(q) : q; break; } }      /* no more digits than are known */
            k0 = logs ? exp(nw[k]) : nw[k]; double cost = bits_of(k0) + words(C.atoms), bits = max(0.0, min(40.0, log2(max(max(base, fabs(nw[k])) / max(max(fabs(fr[k] - nw[k]), sd[k]), 1e-300), 1e-300))) - bits_of(k0)) + form - bar - log2(5.0 * m);
            for (int i = 0; i < k; i++) { cost += price(C.atoms, nw[i]) + (nw[i] < 0); bits += won(fr[i], nw[i], sd[i], fabs(fr[i]), true); }
            if (bits <= SURE || (best.yes && best.cost <= cost)) continue;
            bool spare = false; vec yv(y, y + n); for (int j = 0; k > 1 && j < k && !spare; j++) { vec M1; for (int i = 0; i < m; i++) if (i != j) M1.insert(M1.end(), M.begin() + i * n, M.begin() + (i + 1) * n); spare = witness(M1, m - 1, yv, a, nullptr, less) > bits + bar - SURE; } if (spare) continue;      /* as good a law without that term */
            vec f = whole_of(t, nw), err = C.allow_all(f, 2); vec size(C.n, 0.0); i64 far = 0, mute = 0;
            for (int j = 0; j < m; j++) { const double *a = &C.A[j * C.n]; double mid = logs ? median(vec(a, a + C.n)) : 0; for (i64 r = 0; r < C.n; r++) size[r] = max(size[r], fabs(f[j] * (a[r] - mid))); }
            { double cut = quantile(size, 0.9); for (i64 r = 0; r < C.n; r++) if (size[r] >= cut) { double x = err[r] * wide; far++; mute += x > 0.5 * size[r] && (!logs || x > 0.7); } }
            if (2 * mute > far) continue;                         /* an error as large as the number itself, even on the tenth of the rows with the largest numbers: nothing is said */
            auto sc = C.score(f, -nw[k], 2, wide); if (sc.first < bar + cost + SURE || sc.second < 0.6) continue;
            best.yes = true; best.atoms = C.atoms; best.c = f; best.c0 = -nw[k]; best.level = 9; best.wide = wide; best.target = t; best.share = sc.second; best.rows = (int)C.n; best.cost = cost; best.bits = min(bits, sc.first);
        }
        return best;
    }
};

/* the same work on so many threads, or on as many as the system gives */
template <class W> static void together(i64 threads, W &work) { vector<std::thread> pool; try { for (i64 i = 1; i < threads; i++) pool.emplace_back(work); } catch (...) {} work(); for (auto &t : pool) t.join(); }

static bool better(const Found &a, const Found &b) { if (!b.yes) return true; int x = a.level != 9, y = b.level != 9; if (x != y) return x > y; return ahead(a.share, a.cost, b); }
static Found settle(Table &T, const vector<Atoms> &sets, const vector<char> &wins, double tried, bool noisy) {      /* all sets of atoms over the same columns -> the best law */
    vector<std::unique_ptr<Job>> jobs; vector<Found> got;
    auto plain = [&] {                                            /* f(x) = f(y) is x = y, if it is anything */
        bool same = false; vector<Found> rest; Atoms id;
        for (auto &f : got) {
            bool eq = f.atoms.size() == 2 && f.atoms[0].n == 1 && f.atoms[1].n == 1 && f.atoms[0].i[0] != f.atoms[1].i[0] && f.atoms[0].m[0] == f.atoms[1].m[0] && f.atoms[0].m[0] != ID && f.c0 == 0 && f.c[0] + f.c[1] == 0; int fn = eq ? f.atoms[0].m[0] : 0;
            if (eq && (fn == SQ || fn == ISQ || fn == LOG) && (T.neg[f.atoms[0].i[0]] || T.neg[f.atoms[1].i[0]])) eq = false;
            if (eq) { same = true; int a = min(f.atoms[0].i[0], f.atoms[1].i[0]), b = max(f.atoms[0].i[0], f.atoms[1].i[0]); id = {Atom{1, {a, 0}, {ID, 0}}, Atom{1, {b, 0}, {ID, 0}}}; } else rest.push_back(f);
        }
        if (!same) return; got = rest; Job j(T, id, tried); Found f = j.exact(); if (!f.yes && noisy) f = j.noisy(); if (f.yes) got.push_back(f);
    };
    for (auto &s : sets) { jobs.emplace_back(new Job(T, s, tried)); Found f = jobs.back()->exact(); if (f.yes) got.push_back(f); if (!noisy || !wins[jobs.size() - 1]) jobs.back().reset(); }
    plain(); if (got.empty() && noisy) { for (auto &j : jobs) if (j) { Found f = j->noisy(); if (f.yes) got.push_back(f); } plain(); }
    Found best; for (auto &f : got) if (better(f, best)) best = f; return best;
}

extern "C" {
API void *fdlj_table(int K, i64 n, const double *V, const double *H, const uint8_t *whole, const uint8_t *neg, const double *fine, const double *unit) { return new Table(K, n, V, H, whole, neg, fine, unit); }
API void fdlj_free(void *t) { delete (Table *)t; }
/* could the misses of a set be rounding: a fit on a few hundred rows, with some slack. X, H: atoms x rows; the last atom of a set is the target */
API void fdlj_glance(const double *X, const double *H, i64 rows, const int32_t *sets, i64 nsets, int k, int threads, uint8_t *out) {
    std::atomic<i64> next(0);
    auto work = [&] {
        for (i64 s; (s = next++) < nsets;) try {
            const int32_t *a = sets + s * k; out[s] = 1;      /* also when memory runs out: the judge will say so */
            vector<int> r; for (i64 q = 0; q < rows; q++) { bool ok = true; for (int j = 0; j < k && ok; j++) ok = fin(X[a[j] * rows + q]); if (ok) r.push_back((int)q); }
            Rng g(1000 + (uint64_t)s); if (r.size() < 60) continue;
            if (r.size() > 500) { auto c = g.some((int)r.size(), 500, true); for (int q = 0; q < 500; q++) r[q] = r[c[q]]; r.resize(500); }
            i64 n = (i64)r.size(); vec A(k * n), W(k * n); vector<int32_t> on(k * k, 0); for (int j = 0; j < k; j++) { on[j * k + j] = j + 1; for (i64 q = 0; q < n; q++) { A[j * n + q] = X[a[j] * rows + r[q]]; W[j * n + q] = H[a[j] * rows + r[q]]; } }
            frame f{n, k, k, 2, 0, 1e-13, 1, 1, 1, A.data(), W.data(), on.data()}; Fit F(&f, k - 1); vec c = F.free_fit(); if (c.empty()) { out[s] = 0; continue; }
            vec t, z, far(n), R = F.left(c); F.both(c, t, z); double in = 0; auto o = g.other((int)n); const double *y = F.y(); for (i64 q = 0; q < n; q++) { z[q] /= 1.4; in += z[q] <= 1; far[q] = fabs(R[q] + y[o[q]] - y[q]) / (1.4 * t[q]); } out[s] = in > 0.4 * (double)n && smooth(z, far) > -5;
        } catch (...) {}
    };
    together(min<i64>(threads, nsets / 8 + 1), work);
}
/* groups: sets first[g] .. first[g + 1] stand over the same columns; a set is width atoms of 5 numbers: 1 or 2 factors, column, function, column, function (0 factors: no atom).
 * Stops after `vain` groups in a row without a law. ints: a group 4 + 5 width numbers (found, level, target, rows, the atoms), reals: 5 + width (constant, wide, share, bits, cost, the factors) */
API i64 fdlj_run(void *table, i64 groups, const i64 *first, int width, const int32_t *sets, const uint8_t *wins, double tried, int noisy, i64 vain, int threads, int32_t *ints, double *reals) {
    Table &T = *(Table *)table; std::atomic<i64> next(0), stop(groups); std::mutex lock; vector<char> state(groups, 0); i64 seen = 0, dry = 0; const int I = 4 + 5 * width, D = 5 + width; std::atomic<bool> bad(false);
    auto work = [&] {
        for (i64 g; (g = next++) < stop;) {
            Found f; try {
                vector<Atoms> S; vector<char> w; for (i64 s = first[g]; s < first[g + 1]; s++) { Atoms a; for (int j = 0; j < width; j++) { const int32_t *q = sets + (s * width + j) * 5; if (q[0]) a.push_back(Atom{q[0], {q[1], q[3]}, {q[2], q[4]}}); } S.push_back(a); w.push_back((char)wins[s]); }
                f = settle(T, S, w, tried, noisy != 0);
            } catch (...) { bad = true; }
            int32_t *o = ints + g * I; double *d = reals + g * D; o[0] = f.yes; if (f.yes) { o[1] = f.level; o[2] = f.target; o[3] = f.rows; for (int j = 0; j < width; j++) { int32_t *q = o + 4 + 5 * j; q[0] = 0; if (j < (int)f.atoms.size()) { auto &a = f.atoms[j]; q[0] = a.n; q[1] = a.i[0]; q[2] = a.m[0]; q[3] = a.i[1]; q[4] = a.m[1]; d[5 + j] = f.c[j]; } } d[0] = f.c0; d[1] = f.wide; d[2] = f.share; d[3] = f.bits; d[4] = f.cost; }
            std::lock_guard<std::mutex> l(lock); state[g] = f.yes ? 2 : 1; while (seen < stop && state[seen]) { dry = state[seen] == 2 ? 0 : dry + 1; seen++; if (dry > vain) stop = seen; }
        }
    };
    together(min<i64>(threads, groups), work);
    return bad ? -1 : (i64)stop;
}
}

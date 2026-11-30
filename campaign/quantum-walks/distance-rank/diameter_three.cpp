// Enumerate integral diameter-three arrays and emit every singular candidate.
// Usage: c++ -O3 -std=c++17 diameter_three.cpp -o scan_d3 && ./scan_d3 64
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <stdexcept>

using Int = std::int64_t;
using WideInt = __int128;

// Floating point supplies a starting point. Division corrects it in integers.
Int integer_sqrt(WideInt n) {
    Int r = static_cast<Int>(std::sqrt(static_cast<long double>(n)));
    while (r > 0 && r > n / r) --r;
    while (r + 1 <= n / (r + 1)) ++r;
    return r;
}

bool common_root(Int x, Int k, Int b1, Int b2, Int c2, Int c3) {
    // The four cosine numerators on the common denominator k*b1*b2.
    const Int u0 = k * b1 * b2;
    const Int u1 = x * b1 * b2;
    const Int u2 = (x * (x - (k - b1 - 1)) - k) * b2;
    const Int u3 = (x - (k - b2 - c2)) * (u2 / b2) - c2 * x * b1;
    return u0 + u1 + u2 + u3 == 0 &&
           (x - (k - c3)) * u3 == c3 * u2;
}

int main(int argc, char** argv) {
    if (argc != 2) throw std::invalid_argument("maximum valency required");
    const Int limit = std::stoll(argv[1]);
    if (limit < 2 || limit > 512) throw std::invalid_argument("use valency 2..512");
    std::uint64_t arrays = 0;
    std::uint64_t candidates = 0;
    for (Int k = 2; k <= limit; ++k) {
        for (Int b1 = 1; b1 < k; ++b1) {
            for (Int c2 = 1; c2 < k; ++c2) {
                if (k * b1 % c2 != 0) continue;
                const Int k2 = k * b1 / c2;
                const Int max_b2 = std::min(b1, k - c2);
                for (Int c3 = c2; c3 <= k; ++c3) {
                    const Int step = c3 / std::gcd(k2, c3);
                    for (Int b2 = step; b2 <= max_b2; b2 += step) {
                        const Int layer_edges = k2 * b2;
                        ++arrays;
                        const Int k3 = layer_edges / c3;
                        const Int a = k3 - k2;
                        const Int b = (k3 - k) * b1 - a * (k - b1 - 1);
                        const Int c = (k3 - 1) * k * b1 - a * k;
                        const auto check = [&](Int numerator, Int denominator) {
                            if (numerator % denominator != 0) return;
                            const Int x = numerator / denominator;
                            if (x < -k || x >= k || !common_root(x, k, b1, b2, c2, c3)) return;
                            ++candidates;
                            std::cout << k << ' ' << b1 << ' ' << b2 << ' '
                                      << c2 << ' ' << c3 << ' ' << x << '\n';
                        };
                        if (a == 0) {
                            if (b != 0) check(-c, b);
                            // If a=b=0 then k3=k2=k>=2 and c>0.
                            continue;
                        }
                        const WideInt discriminant = WideInt(b) * b - 4 * WideInt(a) * c;
                        if (discriminant < 0) continue;
                        const Int root = integer_sqrt(discriminant);
                        if (WideInt(root) * root != discriminant) continue;
                        check(-b + root, 2 * a);
                        if (root != 0) check(-b - root, 2 * a);
                    }
                }
            }
        }
    }
    std::cerr << "maximum valency=" << limit << ", arrays=" << arrays
              << ", integer root candidates=" << candidates << '\n';
}

// Count the integral diameter-three arrays without visiting individual b2 values.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <numeric>

int main() {
    std::uint64_t total = 0;
    for (int k = 2; k <= 512; ++k) {
        for (int b1 = 1; b1 < k; ++b1) {
            for (int c2 = 1; c2 < k; ++c2) {
                if (k * b1 % c2 != 0) continue;
                const int k2 = k * b1 / c2;
                const int max_b2 = std::min(b1, k - c2);
                for (int c3 = c2; c3 <= k; ++c3) {
                    total += max_b2 * std::gcd(k2, c3) / c3;
                }
            }
        }
    }
    std::cout << "integral arrays through valency 512: " << total << '\n';
    return total == 5'583'362'419ULL ? 0 : 1;
}

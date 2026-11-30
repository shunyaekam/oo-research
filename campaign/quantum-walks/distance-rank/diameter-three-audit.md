# Independent replay of the diameter-three exclusions

This supplement credits the primary diameter-three calculation to the oo research quantum-walk investigation and the quotient-matrix replay to its independent mathematical challenge. The primary scanner supplies candidate records. The floor sum independently checks the array count, and the quotient-matrix calculation checks all supplied records without the primary symbolic verifier.

For fixed $k,b_1,c_2,c_3$ with integral $k_2=kb_1/c_2$, there are $\lfloor\min(b_1,k-c_2)\gcd(k_2,c_3)/c_3\rfloor$ admissible choices of $b_2$. This counts the multiples of $c_3/\gcd(k_2,c_3)$ in the allowed interval, exactly the choices with integral $k_3=k_2b_2/c_3$.

Let $B$ be the radial intersection matrix, acting on the values of functions constant on each distance layer. Its entries in row $i$ at columns $i-1,i,i+1$ are $c_i,a_i,b_i$. Let $D=\operatorname{diag}(k_0,k_1,k_2,k_3)$ and $N=\sum_i k_i$. The balance identities make $D^{1/2}BD^{-1/2}$ symmetric. For an adjacency eigenvalue $y$ the vector with entries $\sqrt{k_i}u_i(y)$ is an eigenvector of this symmetric matrix. Its squared norm equals $N/m_y$ by the projector row-norm identity, where $m_y$ is the adjacency multiplicity in the graph. Every adjacency eigenvalue occurs in the radial restriction, so nullity greater than one for any $A_i(B)-k_iI$ rules out connectivity of relation $i$. Here $A_i(B)$ is the radial action of the distance-$i$ adjacency matrix, obtained by the distance-matrix recurrence.

For the proposed singular eigenvalue $x$, conjugate $B$ by $D^{1/2}$ inside the trace and expand in this orthonormal eigenbasis. The result is
$$
\operatorname{tr}(\operatorname{diag}(u_i(x))B)
=\sum_y y\frac{m_y}{N}\sum_i k_i u_i(x)u_i(y)^2.
$$
The inner sum, multiplied by $m_y^2/N^2$, is the scalar of $E_y\circ E_y$ on $E_x$. Each Schur square is positive semidefinite, so singularity on $E_x$ forces every inner sum to vanish. Thus a nonzero first trace moment excludes a singularity. This conclusion uses the implication for a realized graph. Its contrapositive can be computed from the array in exact arithmetic.

From the distance-rank directory, with C++17, Python 3 and SymPy 1.14, run

```sh
c++ -O3 -std=c++17 count_diameter_three.cpp -o /tmp/count_diameter_three
/tmp/count_diameter_three
c++ -O3 -std=c++17 diameter_three.cpp -o /tmp/scan_diameter_three
/tmp/scan_diameter_three 512 > /tmp/diameter_three_candidates.txt
python3 audit_diameter_three.py /tmp/diameter_three_candidates.txt
```

The floor sum gives 5,583,362,419 arrays. The replay checks all 26,213 distinct candidate records and excludes 12,567 by disconnected relations, 13,465 by nonintegral multiplicities and the remaining 181 by nonzero first trace moments. The count checks the size of the array range. Completeness of candidate extraction at valency 512 still uses the primary scanner's elimination argument.

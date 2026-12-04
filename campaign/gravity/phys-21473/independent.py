"""Five-field cross-check in the variables defined in audit.md."""
import sympy as S
x,b,s=S.symbols("x b s")
M,N,P,U,V,W=S.symbols("M N P U V W")
a=1-x/4
c=1-b+x/4
b=b+x/4
p,q=3*b,3*c
K=p+q
A,B,C=a-x/2,b+x/2,c+x/2
Z=-N-P+2*V+2*W
D=-M+N-2*U-2*V
fields=(M,N,U,V,W)
# 2 * trace of linearized Einstein eq on each block, not divided by d=3
Einstein=[2*k*t+2*s*D*int(i==0)-3*(s-K)*t+k*Z-12*sign*k*h+24*sign*gamma*t+6*x*t+3*x*(Z+3*(M+N+P))
 for i,(k,t,sign,h,gamma) in enumerate([(s,M,-1,U,A),(-p,N,1,V,B),(-q,P,1,W,C)])]
KR=[(K-s)*h+gamma*(Z+6*t) for h,gamma,t in [(U,A,M),(V,B,N),(W,C,P)]]
eliminate={P:N-2*V+2*W}
pencil=S.Matrix([*Einstein,*KR[:2]]).subs(eliminate).jacobian(fields)
pencil0=pencil.subs(x,0)
print("Pencil", pencil.applyfunc(S.factor))
print("tree characteristic",S.factor(pencil0.det(method="domain-ge")))
atBF=pencil0.subs(s,-1)
right=atBF.nullspace()[0]
left=atBF.T.nullspace()[0]
print("right",right.applyfunc(S.factor).T)
print("left",left.applyfunc(S.factor).T)
ds=S.factor(-(left.T*pencil.diff(x).subs({x:0,s:-1})*right)[0]/(left.T*pencil.diff(s).subs({x:0,s:-1})*right)[0])
assert ds == S.Rational(9,4)
print("ds",ds, "corrected", ds-S.Rational(1,4))
F=D/(S.Rational(2,3)*(s-3*a))
Traceless=2*D+2*M+Z+(K-s+4*a)*F
Dilaton=s*D+s*M-p*N-q*P+2*s*U+2*p*V+2*q*W+(s-K)*Z+3*x*(M+N+P)
# Exact row identities ensure the omitted equations hold near the simple root.
denominator = 4*s + 3*x - 12
assert denominator.subs({s: -1, x: 0}) != 0
dependencies = [
    ("KR-W", KR[-1], [0, -S.Rational(1,6), S.Rational(1,6), 0, 1]),
    ("AdS traceless", Traceless, [-2/denominator, 2/denominator, 0,
                                  -12/denominator, -12/denominator]),
    ("Dilaton", Dilaton, [0, S.Rational(1,3), 0, 0, -2]),
]
for name, omitted, coefficients in dependencies:
    row = S.Matrix([omitted]).subs(eliminate).jacobian(fields)
    residual = row - S.Matrix([coefficients]) * pencil
    assert all(S.cancel(entry) == 0 for entry in residual), name
    print(name, "row identity verified")

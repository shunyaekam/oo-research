#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using Key = uint64_t;
using Row = uint64_t;
using Rows = std::array<Row, 23>;

bool parity(int a, int b) {
    int crossed = ((b & 0x55) << 1) | ((b & 0xaa) >> 1);
    return __builtin_parity(a & crossed);
}
struct Gate { int a, b, p, q; };

bool commutes(Gate a, Gate b) {
    return (a.a != b.a || a.p == b.p) && (a.a != b.b || a.p == b.q)
        && (a.b != b.a || a.q == b.p) && (a.b != b.b || a.q == b.q);
}

struct Catalogue {
    struct Path { Key parent; int gate; int depth; };
    int width;
    int bits;
    int mask;
    std::vector<Gate> gates;
    std::vector<std::array<int, 256>> images;
    std::unordered_map<Key, Path> paths;
    Key identity;

    explicit Catalogue(int width, int maximum) : width(width), bits(2*width), mask((1<<bits)-1) {
        for (int a=0; a<width; ++a) for (int b=a+1; b<width; ++b)
            for (int p=1; p<=3; ++p) for (int q=1; q<=3; ++q)
                gates.push_back({a,b,p,q});
        for (auto g : gates) {
            std::array<int,256> map{};
            for (int word=0; word<=mask; ++word) {
                int a=(word>>(2*g.a))&3, b=(word>>(2*g.b))&3;
                bool anti_a=a && a!=g.p, anti_b=b && b!=g.q;
                map[word]=word ^ ((anti_b ? g.p : 0)<<(2*g.a)) ^ ((anti_a ? g.q : 0)<<(2*g.b));
            }
            images.push_back(map);
        }
        identity=0;
        for (int i=0; i<bits; ++i) identity |= Key(1)<<((bits+1)*i);
        paths.emplace(identity,Path{0,-1,0});
        std::vector<Key> queue{identity};
        for (int level=0; level<maximum; ++level) {
            std::vector<Key> next;
            for (Key x : queue) for (int j=0; j<int(gates.size()); ++j) {
                Key y=apply(x,j);
                if (paths.emplace(y,Path{x,j,level+1}).second) next.push_back(y);
            }
            queue.swap(next);
        }
    }

    Key apply(Key x, int j) const {
        Key y=0;
        const auto& map=images[j];
        for (int i=0; i<bits; i+=2) {
            int a=map[(x>>(i*bits))&mask], b=map[(x>>((i+1)*bits))&mask];
            if (a>b) std::swap(a,b);
            int c=a^b;
            if (c<a) { b=a; a=c; }
            else if (c<b) b=c;
            y|=(Key(a)<<(i*bits))|(Key(b)<<((i+1)*bits));
        }
        return y;
    }

    Key adjusted(const std::array<int,8>& images, int stabilizer, int partner) const {
        Key key = 0;
        int image_s = 0, image_p = 0;
        for (int i=0; i<bits; ++i) {
            if ((stabilizer >> i) & 1) image_s ^= images[i];
            if ((partner >> i) & 1) image_p ^= images[i];
        }
        for (int i=0; i<bits; i+=2) {
            const auto image = [&](int j) {
                if (partner) {
                    return images[j] ^ (parity(1<<j,partner) ? image_s : 0)
                        ^ (parity(1<<j,stabilizer) ? image_p : 0);
                }
                return images[j] ^ (parity(1<<j,stabilizer) ? image_s : 0);
            };
            int a=image(i), b=image(i+1);
            if (a>b) std::swap(a,b);
            int c=a^b;
            if (c<a) { b=a; a=c; }
            else if (c<b) b=c;
            key|=(Key(a)<<(i*bits))|(Key(b)<<((i+1)*bits));
        }
        return key;
    }

    int index(Gate g) const {
        if (g.a>g.b) { std::swap(g.a,g.b); std::swap(g.p,g.q); }
        int pair=g.a*(2*width-g.a-1)/2+g.b-g.a-1;
        return 9*pair+3*(g.p-1)+g.q-1;
    }

    std::vector<int> restore(Key y) const {
        std::vector<int> result;
        for (auto p=paths.at(y); p.gate>=0; p=paths.at(p.parent)) result.push_back(p.gate);
        std::reverse(result.begin(),result.end());
        return result;
    }
};

struct Search {
    std::array<Catalogue,3> tables{{Catalogue(2,4),Catalogue(3,4),Catalogue(4,4)}};
    std::array<std::unordered_set<Key>,3> misses;
    std::vector<Gate> circuit;
    std::vector<int> chosen;
    std::array<std::array<uint64_t,7>,5> tested{}, unique{};
    std::string id;
    int max_width, max_block;
    bool contextual;
    Rows target;
    std::vector<Rows> prefixes;
    std::array<uint64_t,5> contexts{};
    uint64_t adjusted_trials=0;

    void build_prefixes() {
        Rows state = target;
        prefixes.clear();
        for (Gate g : circuit) {
            prefixes.push_back(state);
            for (Row& row : state) {
                int a=(row>>(2*g.a))&3, b=(row>>(2*g.b))&3;
                bool anti_a=a&&a!=g.p, anti_b=b&&b!=g.q;
                row ^= (Row(anti_b ? g.p : 0)<<(2*g.a)) ^ (Row(anti_a ? g.q : 0)<<(2*g.b));
            }
        }
    }

    std::vector<int> local_stabilizers(unsigned wires) const {
        Row mask=0;
        for (unsigned todo=wires; todo; todo &= todo-1) mask |= Row(3) << (2*__builtin_ctz(todo));
        std::array<Row,46> pivots{};
        std::vector<int> span{0};
        for (Row row : prefixes[chosen.front()]) {
            Row outside = row & ~mask;
            while (outside) {
                int index=63-__builtin_clzll(outside);
                if (!pivots[index]) { pivots[index]=row; break; }
                row ^= pivots[index];
                outside = row & ~mask;
            }
            if (outside || !row) continue;
            int local=0, shift=0;
            for (unsigned todo=wires; todo; todo &= todo-1) {
                local |= int((row >> (2*__builtin_ctz(todo))) & 3) << shift;
                shift += 2;
            }
            auto prior=span.size();
            for (size_t i=0; i<prior; ++i) span.push_back(span[i]^local);
        }
        return span;
    }

    bool shorter(const Catalogue& table, Key key, int count, std::vector<int>& result) {
        auto it=table.paths.find(key);
        if (it!=table.paths.end() && it->second.depth<count) {
            result=table.restore(key);
            return true;
        }
        if (count==6) {
            for (int j=0; j<int(table.gates.size()); ++j) {
                Key neighbor=table.apply(key,j);
                if (table.paths.count(neighbor)) {
                    result=table.restore(neighbor);
                    result.push_back(j);
                    return true;
                }
            }
        }
        return false;
    }

    bool try_block(unsigned wires) {
        int width=__builtin_popcount(wires), count=int(chosen.size());
        Catalogue& table=tables[width-2];
        std::array<int,23> local, physical;
        int i=0;
        for (unsigned w=wires; w; w &= w-1) {
            int q=__builtin_ctz(w);
            local[q]=i;
            physical[i++]=q;
        }
        Key key=table.identity, seq=0;
        for (int position : chosen) {
            Gate g=circuit[position];
            int k=table.index({local[g.a],local[g.b],g.p,g.q});
            key=table.apply(key,k);
            seq=(seq<<6)|(k+1);
        }
        ++tested[width][count];
        std::vector<int> result;
        bool found = false;
        int stabilizer=0, partner=0;
        if (!misses[width-2].count(seq)) {
            ++unique[width][count];
            found=shorter(table,key,count,result);
            if (!found) misses[width-2].insert(seq);
        }
        if (!found && contextual) {
            auto local_span=local_stabilizers(wires);
            ++contexts[__builtin_ctz(unsigned(local_span.size()))];
            if (local_span.size()==1) return false;
            std::array<int,8> images{};
            for (int j=0; j<2*width; ++j) images[j]=1<<j;
            for (int position : chosen) {
                Gate g=circuit[position];
                const auto& map=table.images[table.index({local[g.a],local[g.b],g.p,g.q})];
                for (int j=0; j<2*width; ++j) images[j]=map[images[j]];
            }
            for (int s : local_span) {
                if (!s || found) continue;
                for (int v=0; v<=table.mask; ++v) {
                    if (v==s || parity(v,s)) continue;
                    Key adjusted=table.adjusted(images,s,v);
                    if (adjusted==key) continue;
                    ++adjusted_trials;
                    if (shorter(table,adjusted,count,result)) {
                        found=true;
                        stabilizer=s;
                        partner=v;
                        break;
                    }
                }
            }
        }
        if (!found) return false;
        std::cout<<"HIT "<<id<<" "<<count;
        for (int position : chosen) std::cout<<" "<<position;
        std::cout<<" "<<result.size();
        for (int k : result) {
            Gate g=table.gates[k];
            std::cout<<" "<<physical[g.a]<<" "<<physical[g.b]<<" "<<g.p<<" "<<g.q;
        }
        if (stabilizer) std::cout<<" CONTEXT "<<stabilizer<<" "<<partner;
        std::cout<<"\n";
        return true;
    }

    bool visit(int position, unsigned wires) {
        if (chosen.size()>=2 && try_block(wires)) return true;
        if (int(chosen.size())==max_block) return false;
        int end=int(circuit.size());
        for (int next=position; next<end; ++next) {
            Gate g=circuit[next];
            unsigned more=wires|(1u<<g.a)|(1u<<g.b);
            if (__builtin_popcount(more)>max_width) continue;
            bool movable=true;
            for (int k=chosen.front(); k<next; ++k)
                if (std::find(chosen.begin(), chosen.end(), k)==chosen.end() && !commutes(circuit[k],g)) {
                    movable=false;
                    break;
                }
            if (!movable) continue;
            chosen.push_back(next);
            if (visit(next+1,more)) return true;
            chosen.pop_back();
        }
        return false;
    }
};

int main(int argc, char** argv) {
    if (argc!=3 && argc!=4) return 2;
    Search s;
    s.max_width=std::stoi(argv[1]); s.max_block=std::stoi(argv[2]);
    if (s.max_width<2 || s.max_width>4 || s.max_block<2 || s.max_block>6) return 2;
    for (int size=2; size<=4; ++size) {
        std::array<int,5> counts{};
        for (auto& kv : s.tables[size-2].paths) ++counts[kv.second.depth];
        std::cout<<"TABLE "<<size;
        for (int count : counts) std::cout<<" "<<count;
        std::cout<<"\n";
    }
    s.contextual=argc==4 && std::string(argv[3])=="--context";
    if (s.contextual) for (Row& row : s.target) if (!(std::cin>>row)) return 2;
    int n, inputs=0;
    bool found=false;
    while (std::cin>>s.id>>n) {
        ++inputs;
        s.circuit.resize(n);
        for (Gate& g : s.circuit) if (!(std::cin>>g.a>>g.b>>g.p>>g.q)) return 2;
        if (s.contextual) s.build_prefixes();
        for (int i=0; i<n && !found; ++i) {
            Gate g=s.circuit[i];
            s.chosen={i};
            found=s.visit(i+1,(1u<<g.a)|(1u<<g.b));
        }
        if (found) break;
    }
    for (int w=2; w<=s.max_width; ++w) for (int k=2; k<=s.max_block; ++k)
        std::cout<<"COUNTS "<<w<<" "<<k<<" "<<s.tested[w][k]<<" "<<s.unique[w][k]<<"\n";
    if (s.contextual) {
        std::cout<<"CONTEXT_COUNTS";
        for (uint64_t count : s.contexts) std::cout<<" "<<count;
        std::cout<<" "<<s.adjusted_trials<<"\n";
    }
    std::cout<<"DONE "<<inputs<<" "<<found<<"\n";
}

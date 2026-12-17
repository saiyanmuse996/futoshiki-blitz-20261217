import os
import sys
sys.setrecursionlimit(10000)


class Budget(Exception):
    pass


# Board geometry depends only on n, and a test holds many puzzles of
# the same few sizes, so build it once per size instead of per puzzle
# (measured about a tenth of the practice set's solve time).
_GEOM = {}


def geometry(n):
    got = _GEOM.get(n)
    if got is None:
        m = n * n
        peers = []
        row_of = [0] * m
        col_of = [0] * m
        for i in range(m):
            r, c = divmod(i, n)
            row_of[i] = r
            col_of[i] = c
            peers.append(tuple([r * n + cc for cc in range(n) if cc != c] +
                               [rr * n + c for rr in range(n) if rr != r]))
        units = [tuple(r * n + c for c in range(n)) for r in range(n)] + \
                [tuple(r * n + c for r in range(n)) for c in range(n)]
        got = (peers, row_of, col_of, units)
        _GEOM[n] = got
    return got


def solve_one(n, givens, ineq):
    m = n * n
    full = (1 << n) - 1
    peers, row_of, col_of, units = geometry(n)
    less = [[] for _ in range(m)]
    greater = [[] for _ in range(m)]
    for a, b in ineq:
        less[a].append(b)
        greater[b].append(a)
    less = [tuple(x) for x in less]
    greater = [tuple(x) for x in greater]
    degree = [len(less[i]) + len(greater[i]) for i in range(m)]
    nodes = [0]
    budget = [400]

    def propagate(dom, seed):
        stack = list(seed)
        inq = bytearray(m)
        for i in stack:
            inq[i] = 1
        dirty = bytearray(2 * n)
        ndirty = 0
        while stack or ndirty:
            while stack:
                i = stack.pop()
                inq[i] = 0
                d = dom[i]
                if not d:
                    return False
                u = row_of[i]
                if not dirty[u]:
                    dirty[u] = 1
                    ndirty += 1
                u = n + col_of[i]
                if not dirty[u]:
                    dirty[u] = 1
                    ndirty += 1
                if d & (d - 1) == 0:
                    for p in peers[i]:
                        pd = dom[p]
                        if pd & d:
                            nd = pd & ~d
                            if not nd:
                                return False
                            dom[p] = nd
                            if not inq[p]:
                                inq[p] = 1
                                stack.append(p)
                mn = (d & -d).bit_length()
                keep = full ^ ((1 << mn) - 1)
                for j in less[i]:
                    jd = dom[j]
                    nd = jd & keep
                    if nd != jd:
                        if not nd:
                            return False
                        dom[j] = nd
                        if not inq[j]:
                            inq[j] = 1
                            stack.append(j)
                mx = d.bit_length()
                keep2 = (1 << (mx - 1)) - 1
                for j in greater[i]:
                    jd = dom[j]
                    nd = jd & keep2
                    if nd != jd:
                        if not nd:
                            return False
                        dom[j] = nd
                        if not inq[j]:
                            inq[j] = 1
                            stack.append(j)
            for u in range(2 * n):
                if not dirty[u]:
                    continue
                dirty[u] = 0
                ndirty -= 1
                unit = units[u]
                once = 0
                twice = 0
                for i in unit:
                    d = dom[i]
                    twice |= once & d
                    once |= d
                if once != full:
                    return False
                singles = once & ~twice
                while singles:
                    b = singles & -singles
                    singles ^= b
                    for i in unit:
                        if dom[i] & b:
                            if dom[i] != b:
                                dom[i] = b
                                if not inq[i]:
                                    inq[i] = 1
                                    stack.append(i)
                            break
                seen = {}
                for i in unit:
                    d = dom[i]
                    if d.bit_count() == 2:
                        if d in seen:
                            other = seen[d]
                            for j in unit:
                                if j != i and j != other and dom[j] & d:
                                    nd = dom[j] & ~d
                                    if not nd:
                                        return False
                                    dom[j] = nd
                                    if not inq[j]:
                                        inq[j] = 1
                                        stack.append(j)
                        else:
                            seen[d] = i
        return True

    def probing(dom):
        changed = True
        while changed:
            changed = False
            for i in range(m):
                d = dom[i]
                if d & (d - 1) == 0:
                    continue
                dd = d
                while dd:
                    b = dd & -dd
                    dd ^= b
                    trial = dom[:]
                    trial[i] = b
                    if not propagate(trial, (i,)):
                        dom[i] &= ~b
                        if not dom[i]:
                            return False
                        changed = True
                        if not propagate(dom, (i,)):
                            return False
                        if dom[i] & (dom[i] - 1) == 0:
                            break
        return True

    def search(dom, seed):
        if not propagate(dom, seed):
            return None
        best = -1
        bestnum = 0
        bestden = 1
        for i in range(m):
            d = dom[i]
            if d & (d - 1):
                # minimise bit_count / (degree + 2) without floats
                num = d.bit_count()
                den = degree[i] + 2
                if best < 0 or num * bestden < bestnum * den:
                    bestnum = num
                    bestden = den
                    best = i
        if best < 0:
            return dom
        nodes[0] += 1
        if nodes[0] > budget[0]:
            raise Budget
        vals = []
        d = dom[best]
        while d:
            b = d & -d
            d ^= b
            vals.append(b)
        vals.reverse()
        for b in vals:
            nd = dom[:]
            nd[best] = b
            got = search(nd, (best,))
            if got is not None:
                return got
        return None

    dom0 = [full] * m
    seed = []
    seen = bytearray(m)
    for i, g in enumerate(givens):
        if g:
            dom0[i] = 1 << (g - 1)
            seed.append(i)
            seen[i] = 1
    for a, b in ineq:
        for i in (a, b):
            if not seen[i]:
                seen[i] = 1
                seed.append(i)
    try:
        sol = search(dom0[:], seed)
    except Budget:
        # hard tail: singleton-consistency probing at the root, then search
        dom = dom0[:]
        propagate(dom, seed)
        probing(dom)
        budget[0] = 1 << 62
        nodes[0] = 0
        sol = search(dom, ())
    return [d.bit_length() for d in sol]


class _ScanCtx:
    object_hook = None
    object_pairs_hook = None
    parse_float = float
    parse_int = int
    parse_constant = float
    strict = True
    memo = {}


def parse_ints(data):
    # The brief's format is plain integers separated by one space or
    # LF, so turning separators into commas lets the C JSON scanner
    # read the whole input as one array, faster than map(int, split()).
    # Anything else falls back to the plain split parse.
    try:
        from _json import make_scanner
        scan = make_scanner(_ScanCtx())
        text = data.strip().translate(bytes.maketrans(b" \n", b",,"))
        return scan("[" + text.decode() + "]", 0)[0]
    except Exception:
        return list(map(int, data.split()))


def main():
    indir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = None
    try:
        files = sorted(os.listdir(indir))
    except OSError:
        files = []
    if files:
        name = files[0]
        with open(os.path.join(indir, name), "rb") as f:
            data = f.read()
    else:
        data = sys.stdin.buffer.read()
    nums = parse_ints(data)
    pos = 1
    out = []
    for _ in range(nums[0]):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        givens = nums[pos:pos + n * n]
        pos += n * n
        ineq = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            ineq.append((r1 * n + c1, r2 * n + c2))
        sol = solve_one(n, givens, ineq)
        for r in range(n):
            out.append(" ".join(map(str, sol[r * n:(r + 1) * n])))
    text = "\n".join(out) + "\n"
    if name is not None:
        base = name[:-3] if name.endswith(".in") else name
        os.makedirs(outdir, exist_ok=True)
        with open(os.path.join(outdir, base + ".out"), "w") as f:
            f.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()

"""Markdown tables padded so the columns line up in plain text as well as when rendered."""

def table(headers, rows):
    cells = [[str(c) for c in r] for r in rows]
    w = [max(len(str(h)), *(len(r[i]) for r in cells)) for i, h in enumerate(headers)]
    line = lambda vals: "| " + " | ".join(v.ljust(w[i]) if i == 0 else v.rjust(w[i]) for i, v in enumerate(vals)) + " |"
    sep = "|" + "|".join(("-" * (w[i] + 1) + ":") if i else ("-" * (w[i] + 2)) for i in range(len(w))) + "|"
    return "\n".join([line([str(h) for h in headers]), sep] + [line(r) for r in cells])

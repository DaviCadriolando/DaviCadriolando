"""Gera os SVGs do perfil a partir da API oficial do GitHub."""
import json, os, datetime as dt, urllib.request
from html import escape

USER = os.environ.get("PERFIL_USER", "DaviCadriolando")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
BG, BORDA, TXT, CINZA = "#0d1117", "#30363d", "#e6edf3", "#8b949e"
VERDES = ["#161b22", "#064e3b", "#047857", "#10b981", "#6ee7b7"]
CORES = ["#10b981", "#6ee7b7", "#047857", "#8b949e", "#34d399", "#065f46", "#c9d1d9"]
MESES = "Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez".split()
W = 600

def api(url, corpo=None):
    req = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo else None,
        headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "perfil"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def gql(query, **v):
    r = api("https://api.github.com/graphql", {"query": query, "variables": v})
    if "errors" in r:
        raise SystemExit(r["errors"])
    return r["data"]["user"]

def repositorios():
    q = """query($u:String!,$c:String){user(login:$u){repositories(first:100,after:$c,
      ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){pageInfo{hasNextPage endCursor}
      nodes{name description createdAt pushedAt primaryLanguage{name}
      languages(first:20){edges{size node{name}}}}}}}"""
    nos, cursor = [], None
    while True:
        p = gql(q, u=USER, c=cursor)["repositories"]
        nos += p["nodes"]
        if not p["pageInfo"]["hasNextPage"]:
            return nos
        cursor = p["pageInfo"]["endCursor"]

def dias(inicio, fim):
    q = """query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){contributionsCollection(from:$f,to:$t){
      contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}"""
    c = gql(q, u=USER, f=f"{inicio}T00:00:00Z", t=f"{fim}T23:59:59Z")
    return [d for s in c["contributionsCollection"]["contributionCalendar"]["weeks"] for d in s["contributionDays"]]

def texto(x, y, t, tam=16, cor=TXT, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{tam}" fill="{cor}" {extra}>{escape(str(t))}</text>'

def ret(x, y, w, h, cor, r=3):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{cor}"/>'

def salvar(nome, titulo, h, corpo):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" font-family="ui-monospace,Consolas,monospace">'
           f'<rect x=".5" y=".5" width="{W-1}" height="{h-1}" rx="8" fill="{BG}" stroke="{BORDA}"/>'
           + texto(20, 32, "$ " + titulo, 18, "#10b981") + "".join(corpo) + "</svg>")
    with open(f"assets/{nome}.svg", "w", encoding="utf-8") as f:
        f.write(svg)

def linguagens(repos):
    total = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            total[e["node"]["name"]] = total.get(e["node"]["name"], 0) + e["size"]
    soma = sum(total.values()) or 1
    itens = sorted(total.items(), key=lambda i: -i[1])[:7]
    c = []
    for i, (n, v) in enumerate(itens):
        y, cor = 58 + i * 34, CORES[i]
        c += [texto(20, y + 13, n), ret(170, y, 320, 16, VERDES[0]),
              ret(170, y, max(3, 320 * v / soma), 16, cor), texto(505, y + 13, f"{100*v/soma:.1f}%", 14, CINZA)]
    salvar("linguagens", "linguagens (bytes de código)", 70 + 34 * max(1, len(itens)), c or [texto(20, 72, "Sem dados ainda", 14, CINZA)])

def mensal(lista, ano):
    m = [0] * 12
    for d in lista:
        if d["date"].startswith(str(ano)):
            m[int(d["date"][5:7]) - 1] += d["contributionCount"]
    maior = max(m) or 1
    c = []
    for i, v in enumerate(m):
        x, h = 24 + i * 47, 150 * v / maior
        c += [ret(x, 220 - h, 32, h, "#10b981"), texto(x + 16, 212 - h, v, 13, TXT, 'text-anchor="middle"'),
              texto(x + 16, 242, MESES[i], 13, CINZA, 'text-anchor="middle"')]
    salvar("mensal", f"contribuições por mês em {ano}", 260, c)

def calendario(lista):
    niveis = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
    primeiro = dt.date.fromisoformat(lista[0]["date"])
    base = primeiro - dt.timedelta(days=(primeiro.weekday() + 1) % 7)
    c = []
    for d in lista:
        n = (dt.date.fromisoformat(d["date"]) - base).days
        c.append(ret(24 + (n // 7) * 10.4, 52 + (n % 7) * 11, 8.6, 9, VERDES[niveis[d["contributionLevel"]]], 2))
    ativos = sum(d["contributionCount"] > 0 for d in lista)
    total = sum(d["contributionCount"] for d in lista)
    c.append(texto(20, 156, f"{total} contribuições em {ativos} dias ativos", 14, CINZA))
    c.append(texto(410, 156, "menos", 12, CINZA))
    c += [ret(456 + i * 14, 146, 11, 11, v, 2) for i, v in enumerate(VERDES)]
    c.append(texto(532, 156, "mais", 12, CINZA))
    salvar("calendario", "últimos 12 meses", 176, c)

def evolucao(repos):
    ordem = sorted(repos, key=lambda r: r["createdAt"])
    n = len(ordem)
    c = [texto(20, 62, f"{n} repositórios públicos", 16)]
    if n:
        datas = [dt.date.fromisoformat(r["createdAt"][:10]) for r in ordem]
        span = max(1, (dt.date.today() - datas[0]).days)
        pts, y = [], 180
        for i, d in enumerate(datas):
            x = 30 + 540 * (d - datas[0]).days / span
            pts.append(f"{x:.1f},{y:.1f}")
            y = 180 - 90 * (i + 1) / n
            pts.append(f"{x:.1f},{y:.1f}")
        pts.append(f"570,{y:.1f}")
        c += [f'<polyline points="{" ".join(pts)}" fill="none" stroke="#10b981" stroke-width="3"/>',
              texto(30, 200, datas[0].strftime("%m/%Y"), 12, CINZA), texto(570, 200, "hoje", 12, CINZA, 'text-anchor="end"')]
    c.append(texto(20, 232, "Atividade recente", 14, "#10b981"))
    for i, r in enumerate(sorted(repos, key=lambda r: r["pushedAt"] or "", reverse=True)[:4]):
        lang = (r["primaryLanguage"] or {}).get("name", "sem linguagem")
        p = (r["pushedAt"] or r["createdAt"])[:10].split("-")
        c.append(texto(20, 258 + i * 24, f'{r["name"][:28]} | {lang} | {p[2]}/{p[1]}/{p[0]}', 14))
    salvar("evolucao", "evolução dos repositórios", 350, c)

def projeto(repos, nome, arquivo, status, texto_base):
    r = next((r for r in repos if r["name"].lower() == nome.lower()), None)
    desc = (r and r["description"]) or texto_base
    lang = ((r or {}).get("primaryLanguage") or {}).get("name", "linguagem a publicar")
    linhas, atual = [], ""
    for p in desc.split():
        if len(atual) + len(p) > 58:
            linhas.append(atual); atual = ""
        atual = f"{atual} {p}".strip()
    linhas = (linhas + [atual])[:4]
    c = [texto(20, 66 + i * 22, l, 15) for i, l in enumerate(linhas)]
    y = 66 + len(linhas) * 22 + 12
    c += [texto(20, y, lang, 13, CINZA), texto(580, y, status, 13, "#6ee7b7", 'text-anchor="end"')]
    salvar(arquivo, nome, y + 20, c)

if __name__ == "__main__":
    os.makedirs("assets", exist_ok=True)
    hoje = dt.date.today()
    repos = repositorios()
    proprios = [r for r in repos if r["name"].lower() != USER.lower()]
    linguagens(proprios)
    mensal(dias(f"{hoje.year}-01-01", hoje), hoje.year)
    calendario(dias(hoje - dt.timedelta(days=364), hoje))
    evolucao(proprios)
    projeto(repos, "BlueWatch", "bluewatch", "em desenvolvimento", "Projeto relacionado ao monitoramento de redes.")
    projeto(repos, "linux-backup-script", "backup", "concluído", "Script em Bash para automatizar o backup de arquivos no Linux.")

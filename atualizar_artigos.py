"""Lê o blog da Pyros (Google Sites) e atualiza os artigos do link na bio.

Pega, na ordem em que aparecem na página /blog, a capa, o título e o link
de cada artigo, baixa as capas dos mais recentes para assets/capas/ e grava
artigos.js (que a página index.html carrega).

Só usa a biblioteca padrão do Python, para rodar em qualquer lugar
(no computador ou no robô agendado do GitHub Actions).

Uso:  python atualizar_artigos.py [quantos] [pasta_destino]
      (padrão: 1 artigo, nesta pasta; o site usa 3)
"""
import html
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

SITE = "https://www.pyrosconsultoria.com"
BLOG = SITE + "/blog"
QUANTOS = int(sys.argv[1]) if len(sys.argv) > 1 else 1  # link na bio: só o último artigo
AQUI = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path(__file__).resolve().parent
PASTA_CAPAS = AQUI / "assets" / "capas"
SAIDA = AQUI / "artigos.js"
UA = {"User-Agent": "Mozilla/5.0 (link-na-bio Pyros)"}


def baixar(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def ler_artigos(pagina: str) -> list[dict]:
    """Cada cartão do blog é: <img sitesv-images> ... <h1><span>Título</span> ... <a href="/blog/..." aria-label="Clique para ler o artigo">."""
    artigos, vistos = [], set()
    for m in re.finditer(r'<a[^>]+href="(/blog/[^"#]+)"[^>]*aria-label="Clique para ler o artigo"', pagina):
        href = html.unescape(m.group(1))
        if href in vistos:
            continue
        antes = pagina[max(0, m.start() - 12000):m.start()]
        imgs = re.findall(r'<img[^>]+src="(https://[^"]*googleusercontent\.com/sitesv-images[^"]+)"', antes)
        titulos = re.findall(r'<h[1-3][^>]*>.*?<span[^>]*>([^<]{6,})</span>\s*</div>\s*</h[1-3]>', antes, re.S)
        if not imgs or not titulos:
            continue
        vistos.add(href)
        capa = re.sub(r"=w\d+(-h\d+)?$", "", html.unescape(imgs[-1])) + "=w960"
        artigos.append({
            "titulo": html.unescape(titulos[-1]).strip(),
            "link": SITE + urllib.parse.quote(href),
            "capa_url": capa,
        })
    return artigos


def main() -> int:
    pagina = baixar(BLOG).decode("utf-8", "replace")
    artigos = ler_artigos(pagina)[:QUANTOS]
    if not artigos:
        print("Não achei nenhum artigo no blog: a estrutura do site pode ter mudado. Nada foi alterado.")
        return 1

    PASTA_CAPAS.mkdir(parents=True, exist_ok=True)
    manter = set()
    for a in artigos:
        slug = unicodedata.normalize("NFKD", urllib.parse.unquote(a["link"].rsplit("/", 1)[-1]))
        slug = "".join(c for c in slug if not unicodedata.combining(c)).lower()
        nome = re.sub(r"[^a-z0-9]+", "-", slug)[:60].strip("-") or "capa"
        arq = PASTA_CAPAS / f"{nome}.jpg"
        if not arq.exists():
            arq.write_bytes(baixar(a.pop("capa_url")))
        else:
            a.pop("capa_url")
        a["capa"] = f"assets/capas/{arq.name}"
        manter.add(arq.name)
    for velho in PASTA_CAPAS.glob("*.jpg"):  # apaga capas que saíram da lista
        if velho.name not in manter:
            velho.unlink()

    novo = "// Gerado por atualizar_artigos.py. Não editar à mão.\nwindow.ARTIGOS = " + json.dumps(artigos, ensure_ascii=False, indent=2) + ";\n"
    if SAIDA.exists() and SAIDA.read_text(encoding="utf-8") == novo:
        print("Sem artigo novo.")
    else:
        SAIDA.write_text(novo, encoding="utf-8")
        print("Atualizado. Mais recente:", artigos[0]["titulo"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

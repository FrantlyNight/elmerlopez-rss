#!/usr/bin/env python3
"""Gera um feed RSS 2.0 (com imagens) para https://www.elmerlopez.art/

O site é um Square Online sem RSS. Este script lê o sitemap.xml, abre cada
página /product/... e usa as meta tags og:title / og:description / og:image
para montar o feed.xml. Só usa a biblioteca padrão do Python (3.8+).

Uso:  python3 gerar_feed.py            -> cria feed.xml na pasta atual
"""
import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime

SITE = "https://www.elmerlopez.art"
FEED_URL = ""  # opcional: URL pública onde o feed.xml ficará hospedado
MAX_ITEMS = 60
UA = "Mozilla/5.0 (compatible; elmerlopez-rss/1.0)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def meta(page, prop):
    for pat in (
        rf'<meta[^>]+(?:property|name)=["\']{prop}["\'][^>]+content=["\']([^"\']*)["\']',
        rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{prop}["\']',
    ):
        m = re.search(pat, page, re.I)
        if m:
            return html.unescape(m.group(1)).strip()
    return ""


def product_urls():
    """Lê o sitemap (e sub-sitemaps) e devolve [(url, lastmod_datetime|None)]."""
    out, queue = [], [SITE + "/sitemap.xml"]
    while queue:
        root = ET.fromstring(get(queue.pop()))
        for node in root:
            loc = node.findtext("{*}loc", "").strip()
            last = node.findtext("{*}lastmod", "").strip()
            if node.tag.endswith("sitemap"):
                queue.append(loc)
            elif "/product/" in loc:
                try:
                    d = datetime.fromisoformat(last.replace("Z", "+00:00"))
                    if d.tzinfo is None:
                        d = d.replace(tzinfo=timezone.utc)
                except ValueError:
                    d = None
                out.append((loc, d))
    return out


def sort_key(item):
    url, d = item
    pid = int(re.search(r"/(\d+)/?$", url).group(1)) if re.search(r"/(\d+)/?$", url) else 0
    return (d or datetime.min.replace(tzinfo=timezone.utc), pid)


def main():
    urls = sorted(product_urls(), key=sort_key, reverse=True)[:MAX_ITEMS]
    items = []
    for url, d in urls:
        try:
            page = get(url)
        except Exception as e:  # noqa: BLE001
            print(f"falhou {url}: {e}", file=sys.stderr)
            continue
        title = re.sub(r"\s*\(Elmer Lopez Art\)\s*$", "", meta(page, "og:title")) or url
        desc = meta(page, "og:description")
        img = meta(page, "og:image")
        body = ""
        if img:
            body += f'<p><img src="{html.escape(img)}" alt="{html.escape(title)}" style="max-width:100%"/></p>'
        if desc:
            body += f"<p>{html.escape(desc)}</p>"
        pub = f"<pubDate>{format_datetime(d)}</pubDate>" if d else ""
        enc = ""
        if img:
            kind = "image/png" if img.lower().endswith(".png") else "image/jpeg"
            enc = f'<enclosure url="{html.escape(img)}" type="{kind}" length="0"/>' \
                  f'<media:content url="{html.escape(img)}" medium="image"/>'
        items.append(
            f"<item><title>{html.escape(title)}</title><link>{html.escape(url)}</link>"
            f'<guid isPermaLink="true">{html.escape(url)}</guid>{pub}'
            f"<description><![CDATA[{body}]]></description>{enc}</item>"
        )
    now = format_datetime(datetime.now(timezone.utc))
    selflink = f'<atom:link href="{FEED_URL}" rel="self" type="application/rss+xml"/>' if FEED_URL else ""
    feed = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" '
        'xmlns:media="http://search.yahoo.com/mrss/"><channel>'
        f"<title>Elmer Lopez Art</title><link>{SITE}/</link>"
        "<description>Obras novas de Elmer Lopez Art (feed não oficial)</description>"
        f"<language>en</language><lastBuildDate>{now}</lastBuildDate>{selflink}"
        + "".join(items)
        + "</channel></rss>"
    )
    with open("feed.xml", "w", encoding="utf-8") as f:
        f.write(feed)
    print(f"feed.xml gerado com {len(items)} itens")


if __name__ == "__main__":
    main()

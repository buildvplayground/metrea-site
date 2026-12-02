#!/usr/bin/env python3
"""Monta o conteúdo da página WordPress /inicio/ (metrea.one) a partir de deploy-vercel/.

O WP da Métrea bloqueia plugin e arquivo (mu-plugin "Metrea Security Hardening"), então o site entra
como UMA página (template Elementor Canvas) com bloco HTML: CSS e JS inline, imagens na biblioteca de mídia.
Saída em _deploy-wp/pagina/:
  conteudo.html      bloco <!-- wp:html --> com marcadores {{IMG:nome}} no lugar das imagens
  img/               imagens renomeadas metrea-inicio-*.webp|png (nomes únicos na biblioteca)
GTM fica de fora: o WP já carrega o GTM-5B97KXDT pelo GTM4WP.

No ar desde 02/12/2026: página "Início" (ID 3452), www.metrea.one/inicio/. Imagens na mídia com prefixo
metrea-inicio- (vão para o bucket storage.googleapis.com/metrea-wordpress-media pelo WP Stateless).

Para atualizar depois de mexer em deploy-vercel/:
  1. python3 _deploy-wp/montar_pagina_wp.py
  2. imagem nova: subir em Mídia > Adicionar com o nome que está em _deploy-wp/pagina/img/
  3. no wp-admin logado (console do navegador ou REST): trocar cada {{IMG:nome}} pela URL da mídia de mesmo
     nome e mandar POST /wp-json/wp/v2/pages/3452 {"content": ...} com o header X-WP-Nonce
     (nonce em /wp-admin/admin-ajax.php?action=rest-nonce). Não editar a página no Gutenberg/Elementor.
"""
import base64, os, re, shutil

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "deploy-vercel")
OUT = os.path.join(RAIZ, "_deploy-wp", "pagina")
PRIV = "https://www.metrea.one/privacidade-e-cookies/"

def nome_wp(rel):  # assets/img/logo/metrea-icon.png -> metrea-inicio-logo-metrea-icon.png
    return "metrea-inicio-" + rel[len("assets/img/"):].replace("/", "-")

def main():
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(os.path.join(OUT, "img"))
    html = open(os.path.join(SRC, "index.html"), encoding="utf-8").read()
    css = open(os.path.join(SRC, "assets/css/style.css"), encoding="utf-8").read()
    js = open(os.path.join(SRC, "assets/js/main.js"), encoding="utf-8").read()

    # CSS: SVGs de padrão viram data URI (WP não aceita SVG na mídia)
    def svg(m):
        p = os.path.normpath(os.path.join(SRC, "assets/css", m.group(1)))
        return 'url("data:image/svg+xml;base64,%s")' % base64.b64encode(open(p, "rb").read()).decode()
    css = re.sub(r'url\("(\.\./img/patterns/[^"]+\.svg)"\)', svg, css)
    assert "../img" not in css

    head = html.split("<body", 1)[0]
    ld = re.search(r'<script type="application/ld\+json">.*?</script>', head, re.S).group(0)
    fonts = re.search(r'<link href="https://fonts\.googleapis\.com/css2[^>]+>', head).group(0).replace("<link ", "<link data-mt ")
    body = re.search(r'<body[^>]*>(.*)</body>', html, re.S).group(1)
    body = re.sub(r'<!-- Google Tag Manager \(noscript\) -->.*?<!-- End Google Tag Manager \(noscript\) -->', '', body, flags=re.S)
    body = re.sub(r'<script src="assets/js/main\.js[^"]*"></script>', '', body)
    body = body.replace('href="politica-de-privacidade.html"', 'href="%s"' % PRIV)

    usadas = set()
    def img(m):
        rel = m.group(0); usadas.add(rel); return "{{IMG:%s}}" % nome_wp(rel)
    body = re.sub(r'assets/img/[A-Za-z0-9/_.-]+\.(?:webp|png|jpg)', img, body)
    assert "assets/" not in body, re.findall(r'.{30}assets/.{30}', body)

    for rel in sorted(usadas):
        shutil.copy(os.path.join(SRC, rel), os.path.join(OUT, "img", nome_wp(rel)))

    isola = """<script data-mt>(function(){
document.documentElement.setAttribute('data-motion','on');
/* isola o site do tema/Elementor: desliga as folhas de estilo do WP nesta página (menos as nossas e a barra de admin) */
function off(){document.querySelectorAll('link[rel~="stylesheet"],style').forEach(function(el){
 if(el.hasAttribute('data-mt'))return;var id=el.id||'';if(/^(admin-bar|dashicons)/.test(id))return;
 el.disabled=true;if(el.tagName==='LINK')el.media='not all';});}
off();document.addEventListener('DOMContentLoaded',off);window.addEventListener('load',off);})();</script>"""

    conteudo = "\n".join([
        "<!-- wp:html -->",
        "<!-- BuildV: site Métrea (fonte: github.com/buildvplayground/metrea-site, deploy-vercel/). Gerado por _deploy-wp/montar_pagina_wp.py; não editar à mão. -->",
        isola,
        fonts,
        "<style data-mt>\n" + css + "\n</style>",
        # coisas do WP nesta página: Merlin do site antigo some (aqui quem atende é o widget do CRM);
        # cabeçalho fixo desce para baixo da barra de admin (só quem está logado vê a barra)
        "<style data-mt>.merlin-popup-container{display:none!important}"
        "body.admin-bar .hdr,body.admin-bar .progress{top:32px}"
        "@media (max-width:782px){body.admin-bar .hdr,body.admin-bar .progress{top:46px}}</style>",
        ld,
        '<span id="top"></span>',
        body.strip(),
        # JS em data URI base64: o WP (wptexturize) troca && por &#038;&#038; dentro de <script> inline e quebra o código
        '<script data-mt src="data:text/javascript;charset=utf-8;base64,%s"></script>' % base64.b64encode(js.encode("utf-8")).decode(),
        "<!-- /wp:html -->",
    ])
    for bloco in re.findall(r"<script data-mt>(.*?)</script>", conteudo, re.S):
        assert "&" not in bloco, "script inline com & seria quebrado pelo WP"
    open(os.path.join(OUT, "conteudo.html"), "w", encoding="utf-8").write(conteudo)
    print("conteudo.html", len(conteudo.encode()), "bytes;", len(usadas), "imagens")

if __name__ == "__main__":
    main()

"""Generador HTML de Cine para MoVeTe."""

from __future__ import annotations

import html
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote_plus

import generar_ficha

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

POSTER_PLACEHOLDER = "/assets/images/cine-placeholder.jpg"
ESPACIOS_PATH = Path(__file__).with_name("espacios_cine.json")
_ESPACIOS_CACHE: dict[str, dict] | None = None


def esc(valor: object) -> str:
    return html.escape(str(valor or ""), quote=True)


def rango_texto(jueves: datetime) -> str:
    fin = jueves + timedelta(days=6)
    if jueves.month == fin.month:
        return f"{jueves.day} al {fin.day} de {MESES[fin.month - 1]}"
    return f"{jueves.day} de {MESES[jueves.month - 1]} al {fin.day} de {MESES[fin.month - 1]}"


def meta_badges(idioma: str, formato: str) -> str:
    badges = []
    if idioma:
        idi = "Subtitulada" if idioma.lower().startswith("subt") else "Castellano"
        badges.append(f'<span class="pill">{esc(idi)}</span>')
    if formato:
        badges.append(f'<span class="pill">{esc(formato)}</span>')
    return "".join(badges)


def slugify(valor: str) -> str:
    texto = (valor or "").lower()
    reemplazos = {
        "á": "a",
        "é": "e",
        "í": "i",
        "ó": "o",
        "ú": "u",
        "ñ": "n",
    }
    for origen, destino in reemplazos.items():
        texto = texto.replace(origen, destino)
    limpio = []
    for char in texto:
        if char.isalnum():
            limpio.append(char)
        elif limpio and limpio[-1] != "-":
            limpio.append("-")
    return "".join(limpio).strip("-") or "sala"


def clave_espacio(valor: str) -> str:
    texto = unicodedata.normalize("NFKD", str(valor or "").casefold())
    return "".join(char for char in texto if char.isalnum() and not unicodedata.combining(char))


def catalogo_espacios() -> dict[str, dict]:
    global _ESPACIOS_CACHE
    if _ESPACIOS_CACHE is not None:
        return _ESPACIOS_CACHE

    catalogo: dict[str, dict] = {}
    try:
        data = json.loads(ESPACIOS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {"espacios": []}

    for espacio in data.get("espacios", []):
        nombres = [espacio.get("nombre", ""), *espacio.get("aliases", [])]
        for nombre in nombres:
            clave = clave_espacio(nombre)
            if clave:
                catalogo[clave] = espacio

    _ESPACIOS_CACHE = catalogo
    return catalogo


def postal_address(direccion: str | None) -> dict:
    """PostalAddress para el JSON-LD, siempre presente.

    Search Console marca "Falta el campo address (en location)" cuando el
    Place sale solo con name, que era el caso de TODAS las funciones de cine
    alternativo. Si no conocemos la calle igual decimos La Plata, Buenos
    Aires, Argentina; el streetAddress se agrega cuando esta en
    espacios_cine.json.
    """
    addr = {
        "@type": "PostalAddress",
        "addressLocality": "La Plata",
        "addressRegion": "Buenos Aires",
        "addressCountry": "AR",
    }
    calle = str(direccion or "").strip()
    if calle:
        # Las dos, en cualquier orden y repetidas ("La Plata, Buenos Aires").
        calle = re.sub(r"(?:(?:^|,)\s*(?:La Plata|Buenos Aires))+\s*$", "", calle).strip(" ,")
    if calle:
        addr["streetAddress"] = calle
    return addr


def datos_espacio(nombre: str) -> dict:
    original = str(nombre or "").strip()
    # La fuente a veces trae el texto de su botón ("+ Info") en lugar de la sala.
    if not original or re.fullmatch(r"\+?\s*info\.?", original, re.I):
        original = "La Plata"
    espacio = catalogo_espacios().get(clave_espacio(original))
    if not espacio:
        return {"nombre": original, "direccion": "", "maps": ""}

    direccion = str(espacio.get("direccion", "")).strip()
    return {
        "nombre": str(espacio.get("nombre", original)).strip(),
        "direccion": direccion,
        "maps": f"https://www.google.com/maps/search/?api=1&query={quote_plus(direccion)}" if direccion else "",
    }


def nombre_sala(cine: str) -> str:
    nombre = str(cine or "").strip()
    for prefijo in ("Cinema ", "Cine "):
        if nombre.lower().startswith(prefijo.lower()):
            return nombre[len(prefijo):].strip()
    return nombre


def nombre_completo_sala(cine: str) -> str:
    """'CINEMA SAN MARTÍN' -> 'Cinema San Martín'. Así lo busca la gente."""
    nombre = str(cine or "").strip()
    if nombre.isupper():
        nombre = nombre.title()
    return nombre


def slug_sala(cine: str) -> str:
    """URL fija de la sala: /cine/sala/cinema-san-martin/."""
    return slugify(nombre_completo_sala(cine))


def nav_salas(cines: list[dict]) -> str:
    links = []
    for cine in cines:
        nombre = nombre_sala(cine.get("cine", ""))
        if nombre:
            links.append(f'<a class="filter-button" href="#sala-{slugify(nombre)}">{esc(nombre)}</a>')
    if not links:
        return ""
    return f'<div class="pill-row filter-bar sala-nav" aria-label="Tradicional">{"".join(links)}</div>'


def ficha_extra(info: dict | None) -> str:
    if not info:
        return ""

    facts = []

    if info.get("anio"):
        facts.append(f'<span class="movie-fact">🎬 {esc(info["anio"])}</span>')

    if info.get("duracion"):
        try:
            facts.append(f'<span class="movie-fact">⏱ {int(info["duracion"])} min</span>')
        except (TypeError, ValueError):
            pass

    if info.get("generos"):
        facts.append(f'<span class="movie-fact">🎭 {esc(" · ".join(info["generos"]))}</span>')

    if info.get("paises"):
        facts.append(f'<span class="movie-fact">🌎 {esc(" · ".join(info["paises"][:2]))}</span>')

    if info.get("score") not in (None, ""):
        try:
            score = float(info["score"])
            if score > 0:
                facts.append(f'<span class="movie-fact">⭐ {score:.1f}/10</span>')
        except (TypeError, ValueError):
            pass

    if not facts:
        return ""

    return f'<p class="event-meta movie-facts">{" ".join(facts)}</p>'


def creditos_html(info: dict | None) -> str:
    if not info:
        return ""

    partes = []

    if info.get("director"):
        partes.append(f'<p class="movie-credit"><strong>Dir:</strong> {esc(info["director"])}</p>')

    if info.get("elenco"):
        partes.append(f'<p class="movie-credit"><strong>Elenco:</strong> {esc(" · ".join(info["elenco"]))}</p>')

    return "".join(partes)


SINOPSIS_MAX = 220


def sinopsis_html(info: dict | None) -> str:
    """En la cartelera, la sinopsis corta: la completa queda en la ficha."""
    if not (info and info.get("sinopsis")):
        return ""
    texto = str(info["sinopsis"]).strip()
    if len(texto) > SINOPSIS_MAX and info.get("tmdb_id"):
        texto = texto[:SINOPSIS_MAX].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
    return f'<p>{esc(texto)}</p>'


def _minutos(hora: str) -> int:
    """'20:50' -> 1250. Lo de la madrugada (antes de las 6) cuenta como
    después de medianoche del mismo día de cartelera."""
    try:
        h, m = (int(x) for x in str(hora).split(":")[:2])
    except ValueError:
        return -1
    total = h * 60 + m
    return total + 24 * 60 if h < 6 else total


def filas_por_horario(cines: list[dict]) -> list[dict]:
    """Una fila por película, versión y sala, ordenadas por primera función."""
    filas = []
    for cine in cines:
        sala = nombre_sala(cine.get("cine", ""))
        for peli in cine.get("peliculas", []):
            horas = sorted({h for h in peli.get("horarios", []) if _minutos(h) >= 0}, key=_minutos)
            if not horas:
                continue
            filas.append({"titulo": peli.get("titulo", ""), "sala": sala,
                          "sala_slug": slugify(sala), "idioma": peli.get("idioma", ""),
                          "formato": peli.get("formato", ""), "horas": horas,
                          "info": peli.get("tmdb")})
    filas.sort(key=lambda f: (_minutos(f["horas"][0]), f["titulo"].lower()))
    return filas


_SCRIPT_HORARIO = """
<script>
(function () {
  var raiz = document.getElementById("por-horario");
  if (!raiz) return;
  var lista = raiz.querySelector(".horario-lista");
  var filas = Array.prototype.slice.call(lista.querySelectorAll("li[data-horas]"));
  var select = raiz.querySelector("select");
  var mas = raiz.querySelector("[data-ver-mas]");
  var vacio = raiz.querySelector("[data-horario-vacio]");
  var LIMITE = 12, abierto = false;
  function min(h) { var p = h.split(":"); var t = +p[0] * 60 + +p[1]; return +p[0] < 6 ? t + 1440 : t; }
  function ahora() {
    var t = new Date().toLocaleTimeString("en-GB", { timeZone: "America/Argentina/Buenos_Aires", hour: "2-digit", minute: "2-digit" });
    return min(t);
  }
  function aplicar() {
    var desde = select.value === "ahora" ? ahora() : min(select.value);
    var visibles = [];
    filas.forEach(function (li) {
      var horas = li.getAttribute("data-horas").split(",");
      var prox = horas.filter(function (h) { return min(h) >= desde; });
      li.style.display = "none";
      if (!prox.length) return;
      li.querySelector(".horario-hora").textContent = prox[0];
      var resto = li.querySelector(".horario-despues");
      resto.textContent = prox.length > 1 ? "Después: " + prox.slice(1).join(", ") : "";
      visibles.push([min(prox[0]), li]);
    });
    visibles.sort(function (a, b) { return a[0] - b[0]; });
    visibles.forEach(function (v, i) { lista.appendChild(v[1]); v[1].style.display = (abierto || i < LIMITE) ? "" : "none"; });
    mas.style.display = (!abierto && visibles.length > LIMITE) ? "" : "none";
    vacio.style.display = visibles.length ? "none" : "";
  }
  select.addEventListener("change", aplicar);
  mas.addEventListener("click", function () { abierto = true; aplicar(); });
  aplicar();
})();
</script>"""


def bloque_por_horario(cines: list[dict]) -> str:
    """"Qué puedo ver hoy desde las…": película, sala, idioma, formato y la
    próxima función. Sin JavaScript muestra todos los horarios; con
    JavaScript arranca desde la hora actual."""
    filas = filas_por_horario(cines)
    if not filas:
        return ""
    items = []
    for f in filas:
        info = f["info"]
        titulo = esc(f["titulo"])
        if info and info.get("tmdb_id") and info.get("titulo"):
            slug = generar_ficha.slug_pelicula(info.get("titulo", ""), info.get("anio", ""))
            titulo = f'<a href="/cine/pelis/{esc(slug)}/">{titulo}</a>'
        items.append(f"""
        <li data-horas="{esc(','.join(f['horas']))}" style="display:flex;gap:.8rem;align-items:baseline;padding:.55rem 0;border-bottom:1px solid rgba(127,127,127,.25)">
          <strong class="horario-hora" style="min-width:3.2em;font-variant-numeric:tabular-nums">{esc(f['horas'][0])}</strong>
          <span style="flex:1">{titulo}
            <span class="event-meta" style="display:block;margin:.15rem 0 0"><a href="#sala-{esc(f['sala_slug'])}">{esc(f['sala'])}</a></span>
            <span class="pill-row" style="margin:.25rem 0 0">{meta_badges(f['idioma'], f['formato'])}</span>
            <span class="horario-despues event-meta" style="display:block;font-size:.88em">{esc('Horarios: ' + ', '.join(f['horas']))}</span>
          </span>
        </li>""")
    opciones = "".join(f'<option value="{h}:00">Desde las {h}</option>' for h in (14, 16, 18, 20, 22))
    return f"""<section id="por-horario" class="section">
      <h2>¿Qué puedo ver hoy?</h2>
      <p><label>Funciones <select aria-label="Desde qué hora">
        <option value="ahora">desde ahora</option>{opciones}</select></label></p>
      <ol class="horario-lista" style="list-style:none;padding:0;margin:0">{''.join(items)}
      </ol>
      <p class="empty" data-horario-vacio style="display:none">No quedan funciones desde esa hora. Probá más temprano.</p>
      <p><button type="button" class="button small" data-ver-mas style="display:none">Ver todas</button></p>
    </section>{_SCRIPT_HORARIO}"""


def trailer_html(info: dict | None) -> str:
    if info and info.get("trailer"):
        return f'<p><a class="button small trailer-button" href="{esc(info["trailer"])}" target="_blank" rel="noopener">▶ Ver trailer</a></p>'
    return ""


def ficha_link_html(info: dict | None) -> str:
    if not info or not info.get("tmdb_id") or not info.get("titulo"):
        return ""
    slug = generar_ficha.slug_pelicula(info.get("titulo", ""), info.get("anio", ""))
    return f'<p class="movie-ficha-link"><a href="/cine/pelis/{esc(slug)}/">Ver ficha completa →</a></p>'


def imagen_cine(info: dict | None) -> tuple[str, str]:
    if info and info.get("backdrop"):
        return esc(info["backdrop"]), ""
    if info and info.get("poster"):
        return esc(info["poster"]), " portrait-fallback"
    return POSTER_PLACEHOLDER, " portrait-fallback"


def _clave_titulo(titulo: str) -> str:
    return slugify(str(titulo or "").strip())


def agrupar_versiones(peliculas: list[dict]) -> list[dict]:
    """Junta en una sola película las versiones (castellano/subtitulada, 2D/3D).

    El Día publica cada versión como una línea aparte y la página mostraba
    la misma película dos o tres veces seguidas: contenido duplicado para
    Google y una lista más larga para el que mira desde el celular. Se
    respeta el orden de aparición.
    """
    grupos: dict[str, dict] = {}
    orden: list[str] = []
    for peli in peliculas:
        clave = _clave_titulo(peli.get("titulo", ""))
        if not clave:
            continue
        if clave not in grupos:
            grupos[clave] = {"titulo": peli.get("titulo", ""), "tmdb": peli.get("tmdb"), "versiones": []}
            orden.append(clave)
        g = grupos[clave]
        if not g.get("tmdb") and peli.get("tmdb"):
            g["tmdb"] = peli.get("tmdb")
        g["versiones"].append({
            "idioma": peli.get("idioma", ""),
            "formato": peli.get("formato", ""),
            "horarios": list(peli.get("horarios", [])),
        })
    return [grupos[c] for c in orden]


def titulo_corto(titulo: str) -> str:
    """'Spider-Man: Un nuevo día' -> 'Spider-Man'. Para que entren en el title."""
    t = str(titulo or "").strip()
    corto = re.split(r"\s*[:–—]\s*", t, maxsplit=1)[0].strip()
    return corto if len(corto) >= 3 else t


def titulo_y_descripcion_sala(sala: str, direccion: str, pelis: list[dict], rango: str) -> tuple[str, str]:
    """Title y description de /cine/sala/<slug>/.

    Antes: "Cinema City La Plata: cartelera y horarios" para todas las salas
    y todas las semanas — posición 12 a 25 y casi ningún clic. La gente
    busca "<película> cinema la plata" y "horarios de <película> cerca de la
    plata": nombrar las películas de la semana en el title y la descripción
    es lo que conecta la página con esas búsquedas. Google corta en ~60
    caracteres, así que se prueba de más completo a menos.
    """
    # Primero las de más funciones: suelen ser los estrenos fuertes, que
    # son los que la gente busca. El orden de El Día es arbitrario.
    por_funciones = sorted(
        (p for p in pelis if p.get("titulo")),
        key=lambda p: -sum(len(v.get("horarios", [])) for v in p.get("versiones", [])))
    nombres = [p["titulo"] for p in por_funciones]
    cortos = []
    for n in nombres:
        c = titulo_corto(n)
        if c not in cortos:
            cortos.append(c)
    lugar = sala if "la plata" in sala.lower() else f"{sala} La Plata"
    base = f"{lugar}: cartelera"
    marca = " · MoVeTe"
    # De más a menos completo. Si la película con más funciones tiene un
    # nombre largo ("Sensatez y sentimientos") se prueba con las siguientes
    # antes de caer en el título genérico, que no nombra ninguna.
    # Dic/2026: las salas de cine tenían ~2.000 impresiones en 28 días con
    # CTR 0,2-0,6 % y las consultas son "cinema city cartelera y horarios":
    # se prueba primero con "y horarios" y una película, antes que con dos.
    candidatos = []
    top = cortos[:3]
    for c in top:
        y_mas = " y más" if len(cortos) > 1 else ""
        candidatos.append(f"{base} y horarios · {c}{y_mas}")
    for i in range(len(top)):
        for j in range(i + 1, len(top)):
            y_mas = " y más" if len(cortos) > 2 else ""
            candidatos += [f"{base} · {top[i]}, {top[j]}{y_mas}", f"{base} · {top[i]}, {top[j]}"]
    for c in cortos:
        candidatos += [f"{base} · {c} y más" if len(cortos) > 1 else f"{base} · {c}",
                       f"{base} · {c}"]
    candidatos += [f"{base} y horarios{marca}", f"{base} y horarios", base]
    title = next((t for t in candidatos if len(t) <= 62), base[:61].rstrip(" ,·:(") + "…")

    n = len(nombres)
    if n:
        cuantas = "1 película" if n == 1 else f"{n} películas"
        # Google muestra ~155 caracteres: se nombran menos películas antes
        # que dejar la descripción cortada a la mitad.
        for k in (3, 2, 1):
            muestra = ", ".join(nombres[:k]) + (" y más" if n > k else "")
            desc = f"Horarios de {sala} en La Plata, semana del {rango}: {cuantas} — {muestra}."
            if len(desc) <= 130:
                break
        idiomas = {("subt" if str(v.get("idioma", "")).lower().startswith("subt") else "cast")
                   for p in pelis for v in p.get("versiones", []) if v.get("idioma")}
        if idiomas == {"cast", "subt"}:
            desc += " Castellano y subtituladas."
    else:
        desc = f"Cartelera y horarios de {sala} en La Plata para la semana del {rango}."
    if direccion:
        desc += f" Dirección: {direccion.rstrip('.')}."
    return title, desc


def bloque_tradicional(cines: list[dict]) -> str:
    if not cines:
        return '<p class="empty">Esta semana no hay funciones tradicionales.</p>'

    bloques = []

    for cine in cines:
        peliculas = []

        for peli in agrupar_versiones(cine.get("peliculas", [])):
            info = peli.get("tmdb")
            versiones_html = "".join(
                f"""<div class="movie-version" style="display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .6rem;margin:.5rem 0">
                    <div class="pill-row" style="margin:0">{meta_badges(v.get('idioma', ''), v.get('formato', ''))}</div>
                    <ul class="times" style="margin:0">{"".join(f"<li>{esc(h)}</li>" for h in v.get("horarios", []))}</ul></div>"""
                for v in peli["versiones"]
            )
            imagen_url, imagen_clase = imagen_cine(info)

            peliculas.append(
                f"""
                <article class="movie-card">
                  <img class="movie-backdrop{imagen_clase}" src="{imagen_url}" alt="Imagen de {esc(peli.get('titulo'))}" loading="lazy">
                  <div class="movie-card-body">
                    <h3>{esc(peli.get('titulo'))}</h3>
                    {ficha_extra(info)}
                    {creditos_html(info)}
                    {sinopsis_html(info)}
                    {trailer_html(info)}
                    {versiones_html}
                    {ficha_link_html(info)}
                  </div>
                </article>
                """
            )

        bloques.append(
            f"""
            <section class="day-block" id="sala-{slugify(nombre_sala(cine.get('cine', '')))}">
              <h2>{esc(nombre_sala(cine.get('cine')))}</h2>
              <p class="event-meta">{esc(cine.get('direccion'))} · <a href="/cine/sala/{slug_sala(cine.get('cine', ''))}/">Cartelera de {esc(nombre_completo_sala(cine.get('cine', '')))} →</a></p>
              <div class="movie-list">
                {''.join(peliculas)}
              </div>
            </section>
            """
        )

    return "\n".join(bloques)


def bloque_alternativo(funciones: list[dict]) -> str:
    if not funciones:
        return '<p class="empty">Esta semana no hay funciones alternativas.</p>'

    por_fecha: dict[str, list[dict]] = defaultdict(list)

    for funcion in funciones:
        por_fecha[funcion.get("fecha", "")].append(funcion)

    bloques = []

    for fecha in sorted(por_fecha):
        try:
            d = datetime.strptime(fecha, "%Y-%m-%d")
            dia_label = f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]}"
        except ValueError:
            dia_label = fecha

        cards = []

        for funcion in sorted(por_fecha[fecha], key=lambda x: x.get("hora", "")):
            espacio = datos_espacio(funcion.get("espacio", ""))
            direccion = ""
            if espacio["direccion"]:
                direccion = (
                    f'<a class="map-link" href="{esc(espacio["maps"])}" target="_blank" '
                    f'rel="noopener" aria-label="Cómo llegar a {esc(espacio["nombre"])} en Google Maps">'
                    '<img class="map-icon" src="/assets/icons/google-maps.svg" alt="">'
                    '<span class="map-copy">'
                    '<span class="map-label">Cómo llegar</span>'
                    f'<span class="map-address">{esc(espacio["direccion"])}</span>'
                    '</span></a>'
                )
            cards.append(
                f"""
                <article class="event-card independent-cinema-card">
                  <div class="independent-card-topline">
                    <p class="event-date">{esc(funcion.get('hora'))} hs</p>
                    <span class="pill">Independiente</span>
                  </div>
                  <h3>{esc(funcion.get('titulo'))}</h3>
                  <div class="independent-venue">
                    <p class="venue-name">{esc(espacio['nombre'])}</p>
                    {direccion}
                  </div>
                </article>
                """
            )

        bloques.append(
            f"""
            <section class="day-block">
              <h2>{esc(dia_label)}</h2>
              <div class="grid cards">
                {''.join(cards)}
              </div>
            </section>
            """
        )

    return "\n".join(bloques)


def _script_ld(data) -> str:
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def render_schema_cine(cines_tradicional: list[dict], funciones_alternativo: list[dict]) -> str:
    """JSON-LD (Schema.org) para la cartelera de cine: la lista de películas
    (con link a cada ficha) y, aparte, las funciones de cineclubes. Van
    separadas porque Google pide listas de un solo tipo."""
    peliculas = []
    funciones = []
    vistas: set[str] = set()
    for cine in cines_tradicional:
        for peli in agrupar_versiones(cine.get("peliculas", [])):
            clave = _clave_titulo(peli.get("titulo", ""))
            if clave in vistas:
                continue
            vistas.add(clave)
            info = peli.get("tmdb") or {}
            movie = {"@type": "Movie", "name": peli.get("titulo", "")}
            img = info.get("backdrop") or info.get("poster")
            if img:
                movie["image"] = img
            if info.get("director"):
                movie["director"] = {"@type": "Person", "name": info["director"]}
            if info.get("tmdb_id"):
                slug = generar_ficha.slug_pelicula(info.get("titulo", ""), info.get("anio", ""))
                movie["url"] = f"https://movete.info/cine/pelis/{slug}/"
            peliculas.append({"@type": "ListItem", "position": len(peliculas) + 1, "item": movie})
    for f in funciones_alternativo:
        fecha = str(f.get("fecha", "")).strip()
        hora = str(f.get("hora", "")).strip()
        espacio = datos_espacio(f.get("espacio", ""))
        titulo = str(f.get("titulo", "")).strip()
        ev = {
            "@type": "ScreeningEvent",
            "name": titulo,
            "location": {
                "@type": "Place",
                "name": espacio["nombre"],
                "address": postal_address(espacio["direccion"]),
            },
            # Search Console (21/11/2026) marcaba a estas funciones sin
            # description, organizer, offers ni endDate. Se completa con lo que
            # sabemos sin inventar: la sala organiza, la función termina ese
            # día y se avisa en qué sala es. Sin precio ni link: la fuente no
            # los trae.
            "eventStatus": "https://schema.org/EventScheduled",
            "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
            "description": f"Función de cine: {titulo} en {espacio['nombre']}, La Plata.",
            "organizer": {"@type": "Organization", "name": espacio["nombre"]},
            "url": "https://movete.info/cine/",
        }
        if fecha:
            # Con la zona horaria de La Plata: sin offset Google la adivina.
            ev["startDate"] = fecha + (f"T{hora}:00-03:00" if re.match(r"^\d{2}:\d{2}$", hora) else "")
            ev["endDate"] = fecha
        if espacio["nombre"] == "La Plata":
            # No sabemos en qué sala es: no se nombra un organizador.
            del ev["organizer"]
        funciones.append({"@context": "https://schema.org", **ev})
    salida = ""
    if peliculas:
        salida += _script_ld({"@context": "https://schema.org", "@type": "ItemList",
                              "itemListElement": peliculas[:60]})
    if funciones:
        salida += _script_ld(funciones[:60])
    return salida


def telefono_internacional(telefono: str) -> str:
    """'423-5456' -> '+54 221 423-5456'. El Día publica el número local de
    siete cifras; con otro formato se deja como viene."""
    t = str(telefono or "").strip()
    return f"+54 221 {t}" if re.fullmatch(r"\d{3}[- ]?\d{4}", t) else t


def generar(cines_tradicional: list[dict], funciones_alternativo: list[dict],
            jueves: datetime, page_url: str = "https://movete.info/cine/",
            sala: str = "", otras_salas: list[str] | None = None) -> str:
    """page_url fija el canonical y el og:url.

    La edicion archivada (/cine/AAAA-MM-DD/) salia con el canonical de la
    portada, o sea pidiendole a Google que no la indexara. Ahora cada una
    apunta a si misma y el archivo semanal puede rankear por su cuenta.
    """
    rango = rango_texto(jueves)
    fecha_iso = jueves.strftime("%Y-%m-%d")
    trad = bloque_tradicional(cines_tradicional)
    alt = bloque_alternativo(funciones_alternativo)
    salas_nav = nav_salas(cines_tradicional)
    schema_ld = render_schema_cine(cines_tradicional, funciones_alternativo)

    # La gente busca la sala por nombre ("cinema city la plata", "horarios
    # cinema san martin"): cada sala tiene su página fija con la cartelera
    # vigente. Misma plantilla, otros textos y sin la parte independiente.
    page_title = f"Cartelera de cine en La Plata · Horarios de Cinema y Select · MoVeTe"
    page_desc = f"Cartelera de cine en La Plata para encontrar tu función: salas, cineclubes y funciones especiales. Edición semanal del {rango}."
    h1 = "Cartelera de cine en La Plata"
    lead = "La cartelera completa de cine en La Plata: salas comerciales, cine independiente y funciones especiales, actualizada cada semana."
    eyebrow = f"Cine · Edición {fecha_iso}"
    bloque_alt = f"""<section id="cine-alternativo" class="section">
      <h2>Cine independiente y alternativo</h2>
      {alt}
    </section>"""
    jump = """<nav class="section-jump-nav" aria-label="Navegación de cine">
    <a href="#por-horario">Por horario</a>
    <a href="#cine-tradicional">Tradicional</a>
    <a href="#cine-alternativo">Independiente</a>
  </nav>"""
    titulo_trad = "Cine tradicional"
    bloque_llegar = ""
    aviso_vigente = ""
    if sala:
        direccion = (cines_tradicional[0].get("direccion") if cines_tradicional else "") or ""
        pelis_sala = [p for c in cines_tradicional for p in agrupar_versiones(c.get("peliculas", []))]
        # El Día trae "50 Nº 723 - Te. 423-5456": calle y teléfono por separado.
        partes = re.split(r"\s*-\s*Tel?\.?\s*", direccion, maxsplit=1)
        calle = partes[0].strip(" .-")
        telefono = partes[1].strip(" .") if len(partes) > 1 else ""
        page_title, page_desc = titulo_y_descripcion_sala(
            sala, calle + (f" (tel. {telefono})" if telefono else ""), pelis_sala, rango)
        teatro = {"@context": "https://schema.org", "@type": "MovieTheater", "@id": f"{page_url}#lugar",
                  "name": sala, "url": page_url, "address": postal_address(calle)}
        if telefono:
            teatro["telephone"] = telefono_internacional(telefono)
        schema_ld += _script_ld(teatro)
        h1 = f"{sala}: cartelera y horarios"
        nombres = [p["titulo"] for p in pelis_sala]
        if nombres:
            lista = ", ".join(nombres[:-1]) + (f" y {nombres[-1]}" if len(nombres) > 1 else nombres[0])
            lead = f"Esta semana en {sala}: {lista}. Horarios del {rango}; se actualiza cada jueves."
        else:
            lead = f"Las películas y horarios de {sala} en La Plata para esta semana. Se actualiza cada jueves."
        eyebrow = f"Cine en La Plata · Semana del {rango}"
        # Las búsquedas de sala ("cinema rocha cartelera", "cinema city")
        # se repiten todas las semanas: además de la cartelera, la página
        # dice dónde queda y cómo llegar, igual que las salas de en vivo.
        if calle:
            if calle[:1].isdigit():
                calle = "calle " + calle
            maps = f"https://www.google.com/maps/search/?api=1&query={quote_plus(calle + ', La Plata')}"
            tel = f" · Tel. {esc(telefono)}" if telefono else ""
            bloque_llegar = (
                f'\n      <p class="venue-social">{esc(sala)} queda en {esc(calle)}, La Plata{tel}. '
                f'<a href="{esc(maps)}" target="_blank" rel="noopener">Cómo llegar →</a></p>')
        otras = " · ".join(f'<a href="/cine/sala/{slugify(o)}/">{esc(o)}</a>' for o in (otras_salas or []) if o != sala)
        bloque_alt = f"""<section class="card">
      <p class="tag">Otras salas</p>
      <p>{otras}</p>
      <a href="/cine/">Ver toda la cartelera de cine en La Plata →</a>
    </section>""" if otras else ""
        jump = ""
        salas_nav = ""
        titulo_trad = f"Películas en {sala}"

    elif page_url != "https://movete.info/cine/":
        # Edición fechada: nombra su semana, para no repetir el título ni la
        # descripción de la cartelera vigente.
        page_title = f"Cartelera de cine en La Plata del {rango} · MoVeTe"
        page_desc = f"Películas en La Plata, semana del {rango}: salas, horarios, cineclubes y funciones especiales."
        h1 = f"Cartelera de cine en La Plata del {rango}"
        # Queda publicada para siempre: quien caiga en una vieja pasa a la de hoy.
        aviso_vigente = (
            '\n    <div class="edicion-vigente-bar">'
            '<a href="/cine/">Ver la cartelera de esta semana →</a></div>')
    if page_url == "https://movete.info/cine/":
        migas = []
    else:
        migas = [(sala or f"Semana del {rango}", page_url)]
    schema_ld += generar_ficha.schema_migas(
        [("MoVeTe", "https://movete.info/"), ("Cine", "https://movete.info/cine/")] + migas)

    # La invitación al newsletter va después de "¿Qué puedo ver hoy?": al pie
    # casi no la veía nadie (Tres, 31/12/2026). Sin ese bloque, queda al pie.
    por_horario = bloque_por_horario(cines_tradicional)
    invitacion_arriba = generar_ficha.INVITACION if por_horario else ""
    invitacion_pie = "" if por_horario else generar_ficha.INVITACION + "\n"

    return f"""<!doctype html>
<html lang="es-AR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(page_title)}</title>
  <meta name="description" content="{esc(page_desc)}">
  <link rel="canonical" href="{esc(page_url)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="MoVeTe">
  <meta property="og:title" content="{esc(page_title)}">
  <meta property="og:description" content="{esc(page_desc)}">
  <meta property="og:url" content="{esc(page_url)}">
  <meta property="og:image" content="https://movete.info/assets/images/cartelera-cine.jpg">
  <meta name="twitter:card" content="summary_large_image">
  {schema_ld}
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="icon" href="/favicon.ico" sizes="32x32">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <meta name="theme-color" content="#ece3c6" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#1a1611" media="(prefers-color-scheme: dark)">
  <link rel="stylesheet" href="/assets/css/movete.css">
</head>

<body id="top">
  <header class="site-header">
    <a class="brand" href="/">MoVeTe<span>●</span></a>
    <nav class="site-nav" aria-label="Secciones principales">
      <a href="/">Inicio</a>
      <a href="/cine/" aria-current="page">Cine</a>
      <a href="/cine/pelis/">Pelis</a>
      <a href="/en-vivo/">En vivo</a>
      <a href="/mapa/">Mapa</a>
      <a href="#newsletter">Newsletter</a>
    </nav>
  </header>

  {jump}

  <main>{aviso_vigente}
    <section class="hero compact">
      <p class="eyebrow">{esc(eyebrow)}</p>
      <h1>{esc(h1)}</h1>
      <p class="lead">{esc(lead)}</p>{bloque_llegar}
    </section>

    <section class="ad-box sponsor-card">
      <div class="sponsor-kicker">
        <img class="sponsor-logo" src="/assets/images/tres-empanadas-comedia.png" alt="Tres Empanadas Comedia" width="36" height="36" decoding="async">
        <p class="ad-label">Espacio promocional</p>
      </div>
      <h2>Tres Empanadas Comedia</h2>
      <p>Stand up en La Plata. Shows a la gorra, todos los jueves y viernes.</p>
      <a class="button small" href="https://tresempanadas.com.ar/reservas/?utm_source=movete&amp;utm_medium=cine&amp;utm_campaign=sponsor">Reservar lugar</a>
    </section>

    {por_horario}
{invitacion_arriba}
    <section id="cine-tradicional" class="section">
      <h2>{esc(titulo_trad)}</h2>
      {salas_nav}
      {trad}
    </section>

    {bloque_alt}

    <section class="card">
      <p class="tag">También en MoVeTe</p>
      <h2>Más para hacer en La Plata</h2>
      <ul style="line-height:1.8">
        <li><a href="/cine/pelis/">Todas las películas en cartel en La Plata →</a></li>
        <li><a href="/en-vivo/">Teatro, recitales y shows de esta semana →</a></li>
        <li><a href="/en-vivo/hoy/">Qué hacer hoy en La Plata →</a></li>
        <li><a href="/en-vivo/fin-de-semana/">Qué hacer este fin de semana →</a></li>
        <li><a href="/">Agenda cultural de La Plata →</a></li>
      </ul>
    </section>

{invitacion_pie}    <p class="site-notice">La info puede cambiar. Confirmá horarios y disponibilidad con cada sala o espacio; reservá o sacá entradas según corresponda.</p>
    <p class="source-credit">Información de películas y afiches: The Movie Database (TMDb). Este producto usa la API de TMDb pero no está avalado ni certificado por TMDb.</p>
  </main>

  <footer class="site-footer">
    <p class="footer-line">
      <span class="footer-brand">MoVeTe<span>.</span></span>
      <span aria-hidden="true">·</span>
      <span>La Plata</span>
      <span aria-hidden="true">·</span>
      <span>{jueves.year}</span>
      <span aria-hidden="true">·</span>
      <button class="footer-share" type="button" data-share-page title="Avisá que existimos por WhatsApp" aria-label="Avisá que existimos por WhatsApp">Avisá que existimos <img class="share-icon" src="/assets/icons/whatsapp.svg" alt=""></button>
    </p>
  </footer>
  <script src="/assets/js/movete.js" defer></script>
</body>
</html>
"""

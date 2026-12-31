"""Build the public site from explicitly curated data; stdlib only, no network."""
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_BASE = 'https://xinlecao.github.io/'
MAX_SCHOLAR_PDF_BYTES = 5 * 1024 * 1024
RECENT_UPDATE_LIMIT = 3
ALLOWED_HOSTS = {
    'scholar.google.com', 'github.com', 'dblp.org', 'arxiv.org',
    'eprint.iacr.org', 'www.vldb.org', 'doi.org', 'ieeexplore.ieee.org',
    'jianliu.phd', 'xinlecao.github.io',
}


def safe_url(value):
    if not isinstance(value, str) or any(c.isspace() for c in value):
        raise ValueError('URL must be a string without whitespace')
    u = urlsplit(value)
    if u.scheme != 'https' or u.hostname not in ALLOWED_HOSTS or u.username or u.password:
        raise ValueError('Only explicitly allowlisted public HTTPS links are accepted')
    if u.port not in (None, 443):
        raise ValueError('Unexpected port')
    if u.hostname == 'xinlecao.github.io' and ('..' in u.path or not u.path.startswith('/')):
        raise ValueError('Unsafe homepage path')
    return escape(value, quote=True)


def validate(data):
    for key in ('name', 'name_zh', 'email', 'affiliation', 'role', 'research_tagline', 'description', 'updated'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f'Missing text field: {key}')
    if not re.fullmatch(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', data['email']):
        raise ValueError('Invalid public email')
    advisor = data.get('advisor', {})
    if not isinstance(advisor.get('label'), str) or not advisor['label'].strip():
        raise ValueError('Advisor needs a nonempty name')
    safe_url(advisor.get('url'))
    for key in ('bio', 'links', 'news', 'research', 'publications', 'experience', 'service'):
        if not isinstance(data.get(key), list) or not data[key]:
            raise ValueError(f'Missing collection: {key}')
    if any(not isinstance(p, str) for p in data['bio']):
        raise ValueError('Biography paragraphs must be text')
    ids = set()
    preprints = data.get('preprints', [])
    if not isinstance(preprints, list):
        raise ValueError('Preprints must be a list')
    for p in data['publications'] + preprints:
        if not re.fullmatch('[a-z][a-z0-9-]*', p['id']) or p['id'] in ids:
            raise ValueError('Duplicate or unsafe publication ID')
        ids.add(p['id'])
        if not re.fullmatch(r'20\d{2}', p['year']):
            raise ValueError('Invalid publication year')
        if data['name'] not in p['authors'] or not p['links']:
            raise ValueError('A selected publication needs an author and source link')
        if not set(p['equal'] + p['corresponding']).issubset(p['authors']):
            raise ValueError('Authorship marker does not match an author')
        for link in p['links']:
            safe_url(link['url'])
        if 'pdf' in p or 'page' in p:
            expected_pdf = f"papers/{p['id']}.pdf"
            expected_page = f"papers/{p['id']}.html"
            if p.get('pdf') != expected_pdf or p.get('page') != expected_page:
                raise ValueError('Hosted paper PDF and citation page must share papers/<id>')
            if not re.fullmatch(r'20\d{2}/(0[1-9]|1[0-2])', p.get('date', '')):
                raise ValueError('Invalid Scholar publication date')
            if not isinstance(p.get('abstract'), str) or len(p['abstract'].strip()) < 80:
                raise ValueError('Hosted paper needs a public abstract')
            pdf_file = ROOT / 'site' / expected_pdf
            if not pdf_file.is_file() or pdf_file.stat().st_size > MAX_SCHOLAR_PDF_BYTES:
                raise ValueError(f'Missing or oversized hosted PDF: {expected_pdf}')
    for link in data['links']:
        safe_url(link['url'])


def link(item, arrow=False):
    suffix = '<span class="arrow" aria-hidden="true">↗</span>' if arrow else ''
    return f'<a href="{safe_url(item["url"])}" rel="noopener noreferrer">{escape(item["label"])}{suffix}</a>'


MONOGRAM = '''<svg viewBox="0 0 80 46" width="69" height="40" fill="currentColor" aria-hidden="true">
  <path d="M2 15C10 5 15 2 20 8C25 14 24 34 36 36C39 37 41 36 43 35C38 40 31 40 27 35C19 25 19 7 14 9C11 9 6 13 2 15Z"/>
  <path d="M2 39C8 28 33 8 44 4C46 4 47 4 46 5C33 13 16 27 8 37C5 41 3 41 2 39Z"/>
  <path d="M59 18C69 6 66 3 58 8C45 16 34 36 48 34C55 33 66 26 77 18C69 27 46 45 39 34C32 24 54 3 65 3C75 3 65 17 59 18Z"/>
  <path d="M9 44Q30 38 62 38Q29 41 9 44Z"/>
</svg>'''


def plate(content):
    return f'''<svg class="plate" viewBox="0 0 240 144" fill="none" aria-hidden="true"
        stroke-linejoin="round" stroke-linecap="round" stroke="currentColor">{content}</svg>'''


def graph_plate():
    # Two neighbourhoods, with a second outline marking the copied vertex.
    nodes = [(15,83),(39,38),(51,99),(79,69),(89,18),(111,118),(128,52),
             (155,28),(170,87),(184,125),(210,59),(226,102),(133,85)]
    edges = [(0,1),(0,2),(0,3),(1,2),(1,3),(1,4),(2,3),(2,5),(3,4),
             (3,5),(3,6),(4,6),(5,8),(6,7),(6,8),(7,8),(7,10),(8,9),
             (8,10),(8,11),(9,11),(10,11)]
    drawing = ['''<path class="wash" d="M9 88C24 55 46 34 78 22S109 21 120 57Q117 87 99 104T40 111Q19 106 9 88Z"/>
        <path class="wash" d="M149 25Q201 27 224 83T189 129Q169 130 139 92Q123 74 149 25Z"/>''']
    for i,(a,b) in enumerate(edges):
        x,y = nodes[a]
        u,v = nodes[b]
        bend = (i*7 % 11)-5
        drawing.append(f'<path class="edge" d="M{x} {y} Q{(x+u)//2+bend} {(y+v)//2-bend} {u} {v}"/>')
    drawing.append('''<path class="echo" d="M14 85Q47 70 79 70L89 19M38 36L51 101Q85 111 111 120M154 26L169 88L210 60M127 54Q149 66 172 87"/>
        <path class="route" d="M39 38Q55 59 79 69Q104 64 128 52L155 28"/>
        <path class="dotted" d="M79 69Q108 104 133 85L170 87M133 85L111 118M133 85L128 52"/>
        <path class="annotation" d="M82 55C97 31 126 28 135 72M130 68L135 73L138 66"/>''')
    for i,(x,y) in enumerate(nodes):
        kind = 'copper' if i in (3,12) else 'ink' if i in (1,6,7) else 'blank'
        radius = 7 if i in (3,12) else 4.6 if i % 2 else 4.1
        drawing.append(f'<ellipse class="{kind}" cx="{x}" cy="{y}" rx="{radius}" ry="{radius+0.35}"/>')
    drawing.append('''<path class="echo" d="M71 69C69 59 87 57 88 68S70 82 71 69M125 86C124 75 139 73 141 84S125 97 125 86"/>
        <text x="63" y="59">v</text><text x="143" y="79">v′</text>''')
    return plate(''.join(drawing))


def tree_plate():
    # A search path through a tree of buckets. A few pencil marks add depth.
    coords = [(118,14),(60,48),(177,48),(31,84),(89,83),(149,84),(207,83),
              (16,121),(46,120),(75,121),(104,120),(133,120),(163,121),(193,119),(223,120)]
    route = (0,2,5,11)
    drawing = ['''<path class="wash" d="M112 8Q140 18 185 43L159 84L177 127L155 131L137 83L166 46L109 23Z"/>
        <path class="echo" d="M12 132Q65 134 112 131M142 134L233 131M151 137L171 135"/>''']
    for i,(x,y) in enumerate(coords[1:],1):
        px,py = coords[(i-1)//2]
        style = 'route' if i in route else 'edge'
        drawing.append(f'<path class="{style}" d="M{px} {py+4} Q{(px+x)//2+2-i%5} {(py+y)//2} {x} {y-4}"/>')
    for i,(x,y) in enumerate(coords):
        size = (1.18 if not i else 1.02 if i<3 else .89 if i<7 else .7)
        kind = 'copper' if i == 11 else 'blue' if i in route else 'blank'
        drawing.append(f'''<g transform="translate({x} {y}) rotate({(i*3)%5-2}) scale({size})">
          <path class="echo" d="M-15 6L-12 9L17 8L17 -4L14 -6M-11 9L-8 6M-6 9L-3 6M0 9L3 6M6 9L9 6M11 9L14 6"/>
          <path class="{kind}" d="M-15 -6Q-4 -7 15 -6L14.5 6Q2 7 -14.5 6Z"/>
          <path class="edge" d="M-5 -6L-5.4 6M5 -6L5.6 6"/></g>''')
    drawing.append('''<path class="annotation" d="M137 9Q178 8 189 33M183 30L189 34L190 27"/>
        <text x="193" y="28">k</text>''')
    return plate(''.join(drawing))


def points(coords, kind='ink', radius=4):
    return ''.join(f'<circle class="{kind}" cx="{x}" cy="{y}" r="{radius}"/>'
                   for x, y in coords)


def margin_plate():
    # Two point clouds, a curved separating boundary, and a local radius.
    return plate('''<path class="wash" d="M18 79Q21 19 83 19Q116 15 151 35C105 49 138 103 70 116Q16 114 18 79Z"/>
      <path class="edge" d="M46 129C168 111 65 29 193 12"/>
      <path class="echo" d="M49 131C166 115 68 30 191 11"/>
      <path class="dotted" d="M31 114C149 94 45 24 152 8M87 135C192 107 90 44 210 26"/>
      <path class="echo" d="M116 121l-3 -11m13 4l-5 -11m14 2l-7 -10m14 0l-9 -9m13 0l-10 -7m14 -3l-10 -6"/>
      <circle class="blank" cx="78" cy="65" r="27"/>
      <path class="annotation" d="M78 65L104 72L98 67M104 72L97 74"/>
      <text x="87" y="62">ε</text>'''
      + points([(32,48),(48,25),(24,80),(79,23),(102,31),(44,94),(73,103),(39,67)])
      + points([(78,65)], 'ink', 5.2)
      + ''.join(f'<path class="copper" d="M{x} {y-5}l5 9h-10Z"/>'
                for x,y in [(149,104),(164,79),(176,120),(200,92),(185,67),
                            (211,52),(161,51),(214,112)]))


def interoperability_plate():
    def database(x, angle, highlight):
        return f'''<g transform="translate({x} 70) rotate({angle})">
          <path class="blank" d="M-34 -32V32C-34 49 34 49 34 32V-32"/>
          <path class="{highlight}" d="M-34 -10C-34 7 34 7 34 -10V11C34 28 -34 28 -34 11Z"/>
          <ellipse class="blue" cy="-32" rx="34" ry="12"/>
          <path class="echo" d="M-31 -31C-26 -42 18 -45 29 -34M31 -29Q30 6 32 31M-30 -21V33
             M-31 -4l7 7m-7 -2l9 10m-9 -4l8 9m-8 -3l5 5m-5 4l8 9m-7 -2l7 8"/>
        </g>'''
    return plate('''<path class="wash" d="M7 113Q56 99 88 112Q80 123 24 121ZM146 113Q187 105 231 112Q217 124 161 121Z"/>
        <path class="edge" d="M74 27Q114 -8 167 27L157 26M167 27L162 18"/>
        <path class="annotation" d="M164 110Q117 149 74 109L84 112M74 109L77 119"/>'''
        + database(45, -2, 'blue') + database(195, 2, 'copper') + '''
        <g transform="rotate(-30 120 69)" stroke-width="2.6">
          <rect x="91" y="60" width="34" height="18" rx="9"/>
          <rect x="115" y="60" width="34" height="18" rx="9" stroke="#98603a"/>
          <path d="M123 64q5 7 -3 12" stroke="var(--paper)" stroke-width="6"/>
          <path d="M123 64q5 7 -3 12"/>
        </g>''')


def dependency_plate():
    # Equal values of the left attribute agree on the right attribute.
    figures = ['''<path class="wash" d="M21 22L97 19L99 131L19 128ZM159 29L215 31L219 119L161 120Z"/>
      <text x="50" y="19">X</text><text x="182" y="19">Y</text>
      <path class="edge" d="M23 25L92 24L93 126L22 127ZM163 31L214 33L215 116L162 117Z"/>
      <path class="echo" d="M24 45L92 46M23 65L93 64M23 87L92 86M23 106L93 107M163 60L214 61M162 88L214 89M26 26L24 125M211 34L212 113"/>
      <path class="edge" d="M94 35Q124 34 148 46M94 77C116 77 121 47 148 46L142 41M148 46L142 51
        M94 98Q121 96 148 103L141 97M148 103L141 107"/>
      <path class="annotation" d="M94 55C113 55 123 74 149 74M94 116C116 114 123 78 149 74L142 70M149 74L144 80"/>''']
    for y, kind in [(35,'ink'), (55,'copper'), (76,'ink'), (97,'blank'), (116,'copper')]:
        figures.append(points([(37,y)],kind,4.6))
        figures.append(f'<path class="edge" d="M51 {y}l{18 if kind=="ink" else 29} -.4"/>')
    return plate(''.join(figures) + points([(188,46)],'ink',6)
                 + points([(188,74)],'copper',6) + points([(188,103)],'blank',6))


def frequency_plate():
    bars = []
    for i, height in enumerate((12,23,45,73,85,65,37,23,31,47,61,43,25,14)):
        x = 24+14*i
        kind = 'copper' if i in (4,10) else 'blue'
        bars.append(f'<path class="{kind}" d="M{x} 117l.6 -{height}l9 -.6L{x+10} 117Z"/>')
        if height >= 35:
            bars.append(f'<path class="echo" d="M{x+1} 112l7 -8m-7 2l7 -8m-7 2l7 -8"/>')
    return plate('''<path class="wash" d="M14 122C41 99 55 13 80 11S108 91 138 71S164 2 225 122Z"/>'''
                 + ''.join(bars) + '''
       <path class="edge" d="M14 17L14 118L229 117M10 23L14 16L18 23M223 113L229 117L223 121"/>
       <path class="echo" d="M14 119Q114 115 226 120M16 22L13 114"/>
       <path class="annotation" d="M24 98C58 69 57 20 83 20C107 20 104 83 131 84S154 43 169 42Q183 37 216 91"/>''')


def inspection_plate():
    # A lens and field notes on an encrypted table.
    return plate('''<path class="wash" d="M25 42L144 18L176 109L42 128ZM144 90L162 82L222 129L205 137Z"/>
      <g transform="rotate(-6 90 72)">
        <path class="blank" d="M24 29L153 28L154 117L23 116Z"/>
        <path class="blue" d="M23 46L24 29L153 28L154 45Z"/>
        <path class="edge" d="M24 64L153 63M23 81L148 82M23 98L154 99M64 29L63 116M108 29L109 115"/>
        <path class="echo" d="M29 31L42 44M36 31L49 44M44 32L56 43M52 31L60 40M20 35L19 120L148 121"/>
        <path class="edge" d="M33 54h18M32 72h20M33 89h18M32 106h21M73 54h18M74 72h14M74 89h21M74 106h19M117 107h27"/>
      </g>
      <g transform="translate(144 62) rotate(39)">
        <path class="copper" d="M42 -5L94 -7Q103 0 95 7L42 5Z"/>
        <path class="edge" d="M54 -5L54 5M58 -5L58 5M60 3L94 4"/>
      </g>
      <circle class="blue" cx="144" cy="62" r="45"/>
      <circle class="blank" cx="144" cy="62" r="39"/>
      <path class="echo" d="M107 57Q112 35 136 26M112 40L116 36M174 86L181 75M169 94L178 86"/>
      <path class="edge" stroke-width="3" d="M132 57V49C132 32 156 32 156 49V57"/>
      <path class="copper" d="M126 56L162 55L161 80Q144 82 126 80Z"/>
      <path fill="currentColor" d="M143 69a4 4 0 1 1 3 0l1 6h-6Z"/>''')


def payment_plate():
    layers = [[(19,40),(19,73),(19,106)], [(67,y) for y in (19,53,91,125)],
              [(112,54),(112,93)]]
    lines = ['''<path class="wash" d="M8 87Q17 31 65 10L122 47L123 93L72 134Q29 123 8 87Z"/>''']
    for layer, targets in zip(layers, layers[1:]):
        for x, y in layer:
            for u, v in targets:
                lines.append(f'<path class="edge" d="M{x} {y}L{u} {v}"/>')
    lines.extend(points(row,kind,5.6) for row,kind in zip(layers, ('blank','blue','ink')))
    return plate(''.join(lines) + '''
      <path class="annotation" d="M117 36Q151 4 186 24L177 25M186 24L182 16"/>
      <path class="edge" d="M181 122Q145 135 117 108L120 117M117 108L126 110"/>
      <ellipse class="copper" cx="186" cy="73" rx="38" ry="36"/>
      <circle class="blank" cx="181" cy="72" r="36"/>
      <circle class="copper" cx="181" cy="72" r="30"/>
      <path class="echo" d="M158 68Q160 52 178 48M191 95Q201 91 205 78M218 65l5 5m-5 1l5 5m-6 1l5 5m-6 1l4 5m-7 0l4 5m-8 1l3 4"/>
      <path d="M166 71L178 83L197 60" stroke-width="3.5"/>''')


def order_plate():
    # Disjoint output intervals on an ordered scale.
    drawing = ['''<path class="wash" d="M115 32L85 106L158 107Z"/>
        <path class="edge" d="M15 32Q105 31 225 32L218 27M225 32L218 36M14 106Q130 104 226 106L219 100M226 106L219 110"/>
        <path class="echo" d="M17 34Q54 33 102 34M126 107L222 108"/>
        <path class="annotation" d="M84 115L85 121L156 120L157 115"/>
        <text x="109" y="22">x</text>''']
    for x, left, right, kind in ((43,20,66,'blue'),(115,85,156,'copper'),(189,173,210,'blue')):
        drawing.append(f'<path class="{kind}" d="M{left} 99L{right} 100V111L{left} 112Z"/>')
        for dest in (left+5, (left+right)//2, right-5):
            drawing.append(f'''<path class="{'annotation' if x==115 else 'edge'}"
              d="M{x} 33Q{x-4} 63 {dest} 94l-4 -6M{dest} 94l3 -7"/>''')
        drawing.append(points([(x,32)], kind, 5))
    return plate(''.join(drawing))


def proximity_plate():
    dots = [(12,49),(32,82),(46,30),(58,116),(68,62),(85,94),(106,37),
            (110,75),(122,120),(141,20),(146,60),(153,98),(174,40),
            (176,80),(190,118),(200,57),(223,35),(225,88)]
    links = [(0,1),(0,2),(1,3),(1,4),(2,4),(2,6),(3,5),(4,5),(4,6),(4,7),
             (5,7),(5,8),(6,7),(6,9),(6,10),(7,10),(7,11),(8,11),(8,14),
             (9,12),(9,10),(10,12),(10,13),(10,11),(11,13),(11,14),
             (12,13),(12,15),(12,16),(13,14),(13,15),(14,17),(15,16),(15,17)]
    strokes = ['''<ellipse class="wash" cx="173" cy="66" rx="48" ry="47"/>
      <ellipse class="dotted" cx="173" cy="66" rx="43" ry="44"/>''']
    for i, j in links:
        x,y = dots[i]
        u,v = dots[j]
        strokes.append(f'<path class="echo" d="M{x} {y}L{u} {v}"/>')
    strokes.append('''<path class="route" d="M12 49Q19 66 32 82L68 62L110 75L146 60"/>
      <path class="annotation" d="M149 60L169 64L176 80M171 63L174 40M171 63L201 57"/>''')
    strokes.extend(points([(x,y)],'ink' if i in (0,1,4,7,10,12,13,15) else 'blank',4)
                   for i,(x,y) in enumerate(dots))
    strokes.append('''<path class="copper" d="M171 54L174 61L182 62L175 67L177 75L171 70L164 74L166 66L160 61L168 61Z"/>
        <text x="188" y="81">q</text>''')
    return plate(''.join(strokes))


def tiers_plate():
    # Stacked planes carry a small warm tier and a larger cool tier.
    return plate('''<path class="wash" d="M14 103L71 73L231 96L168 134Z"/>
      <path class="blank" d="M18 94L81 65L225 86L225 96L164 129L18 106Z"/>
      <path class="blue" d="M18 94L81 64L225 86L164 119Z"/>
      <path class="edge" d="M164 119V129M48 100L109 68M76 104L136 73M105 109L165 77M135 114L194 81M37 84L184 108M59 74L205 96"/>
      <path class="echo" d="M22 98L28 104M29 99L35 106M36 100L42 108M43 101L49 109M51 102L57 110M58 103L64 111M101 112L110 119M109 113L118 120M119 114L127 121M129 116L137 123M140 118L148 125M149 120L156 126"/>
      <path class="dotted" d="M67 55L67 91M150 63L150 100M184 48L184 82"/>
      <path class="blank" d="M67 44L103 25L184 37V47L150 66L67 54Z"/>
      <path class="copper" d="M67 44L103 25L184 37L150 56Z"/>
      <path class="annotation" d="M96 48L130 29M122 52L157 33M84 35L166 47"/>
      <path class="edge" d="M150 56V66M47 72C22 28 42 13 82 21L73 25M82 21L76 14"/>
      <path class="echo" d="M42 67Q22 31 49 22M70 48L76 54M76 48L83 55M83 49L91 56"/>
      <path class="annotation" d="M196 40Q222 45 208 70L206 62M208 70L216 66"/>''')


def expansion_plate():
    # Balanced RL expansion splits alternating leaves (00, 10) into four-slot child buckets.
    def bucket4(x, y, w, h, kind):
        hw, hh = w / 2, h / 2
        q1, q3 = -w / 4, w / 4
        return f'''<g transform="translate({x} {y})">
          <path class="{kind}" d="M{-hw:.1f} {-hh:.1f}Q0 {-hh-0.6:.1f} {hw:.1f} {-hh:.1f}V{hh:.1f}Q0 {hh+0.6:.1f} {-hw:.1f} {hh:.1f}Z"/>
          <path class="edge" d="M{q1:.1f} {-hh:.1f}V{hh:.1f}M0 {-hh:.1f}V{hh:.1f}M{q3:.1f} {-hh:.1f}V{hh:.1f}"/>
        </g>'''
    parts = ['''<path class="wash" d="M12 122Q24 72 64 46Q98 20 120 16Q154 24 176 48Q198 76 175 128Q142 136 122 116Q98 92 67 126Q35 135 12 122Z"/>
      <path class="edge" d="M120 24L64 47.5M120 24L176 47.5M64 58.5L36 81M64 58.5L92 81M176 58.5L148 81M176 58.5L204 81"/>
      <path class="route" d="M36 91L21 117M36 91L51 117M148 91L133 117M148 91L163 117"/>
      <path class="dotted" d="M82 104H102M194 104H214"/>
      <path class="annotation" d="M64 125Q92 135 120 125L114 122M120 125L115 129"/>
      <text x="184" y="27">Z=4</text>''']
    parts.append(bucket4(120, 18, 30, 11, 'blank'))
    for x in (64, 176):
        parts.append(bucket4(x, 53, 27, 10.5, 'blank'))
    for x, kind in ((36, 'blue'), (92, 'blank'), (148, 'blue'), (204, 'blank')):
        parts.append(bucket4(x, 86, 24, 10, kind))
    for x in (21, 51, 133, 163):
        parts.append(bucket4(x, 122, 21, 9.5, 'copper'))
    return plate(''.join(parts))


LEAD_PAPERS = ('grove', 'omap')
PLATES = {
    'grove': graph_plate, 'omap': tree_plate, 'ndss2027': margin_plate,
    'interoperability': interoperability_plate, 'fd': dependency_plate,
    'frequency': frequency_plate, 'cryptanalysis': inspection_plate,
    'zkcmp': payment_plate, 'path-oram-expansion': expansion_plate,
    'ndope': order_plate, 'sylva': proximity_plate,
    'tieredomap': tiers_plate,
}


def format_authors(p, name):
    authors = []
    for author in p['authors']:
        text = escape(author)
        if author == name:
            text = f'<strong>{text}</strong>'
        if author in p['equal']:
            text += '<sup aria-label="equal contribution">*</sup>'
        if author in p['corresponding']:
            text += '<sup aria-label="corresponding author">†</sup>'
        authors.append(text)
    return ', '.join(authors)


def publication(p, name):
    note = f'<span class="pub-note">{escape(p["note"])}</span>' if p['note'] else ''
    links = ''.join(link(item, arrow=True) for item in p['links'])
    draw = PLATES.get(p['id'])
    figure = draw() if draw else ''
    feature = ' data-illustrated' if draw else ''
    if p['id'] in LEAD_PAPERS:
        feature += ' data-featured'
    title_url = f"{PUBLIC_BASE}{p['page']}" if p.get('page') else p['links'][0]['url']
    return f'''<li class="publication" id="pub-{p['id']}"{feature}>
      {figure}<p class="venue">{escape(p['venue'])} <span class="pub-year">{escape(p['year'])}</span>{note}</p>
      <h3 class="pub-title"><a href="{safe_url(title_url)}">{escape(p['title'])}</a></h3>
      <p class="authors">{format_authors(p, name)}</p>
      <div class="pub-links" aria-label="Resources for {escape(p['title'], quote=True)}">{links}</div>
    </li>'''


def render_paper_page(p, data):
    name = escape(data['name'])
    title = escape(p['title'])
    title_attr = escape(p['title'], quote=True)
    pdf_url = safe_url(f"{PUBLIC_BASE}{p['pdf']}")
    page_url = safe_url(f"{PUBLIC_BASE}{p['page']}")
    author_metas = '\n  '.join(
        f'<meta name="citation_author" content="{escape(a, quote=True)}">'
        for a in p['authors']
    )
    report_metas = ''
    if p.get('report_number'):
        report_metas = (
            '\n  <meta name="citation_technical_report_institution" content="Cryptology ePrint Archive">'
            f'\n  <meta name="citation_technical_report_number" content="{escape(p["report_number"], quote=True)}">'
        )
    note = f'<span class="pub-note">{escape(p["note"])}</span>' if p['note'] else ''
    links = ''.join(link(item, arrow=True) for item in p['links'])
    marks = [m for ok, m in ((bool(p['equal']), '* Equal contribution'),
                             (bool(p['corresponding']), '† Corresponding author')) if ok]
    legend = f'<p class="authors" style="margin-top:4px;font-size:12.5px">{escape(" · ".join(marks))}</p>' if marks else ''
    draw = PLATES.get(p['id'])
    figure = draw() if draw else ''
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{escape(p['abstract'][:220], quote=True)}">
  <meta name="theme-color" content="#fcfbf7">
  <meta name="citation_title" content="{title_attr}">
  {author_metas}
  <meta name="citation_publication_date" content="{escape(p['date'], quote=True)}">{report_metas}
  <meta name="citation_pdf_url" content="{pdf_url}">
  <link rel="canonical" href="{page_url}">
  <title>{title} | {name}</title>
  <link rel="stylesheet" href="../assets/style.css">
  <link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
</head>
<body id="top">
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="wordmark" href="{PUBLIC_BASE}" aria-label="{name}">{MONOGRAM}</a>
      <nav aria-label="Paper navigation">
        <a href="{PUBLIC_BASE}#preprints">← All publications</a>
      </nav>
    </div>
  </header>
  <main class="wrap paper-main" id="main">
    <article class="publication" data-illustrated style="padding-top:8px">
      {figure}<p class="venue">{escape(p['venue'])} <span class="pub-year">{escape(p['year'])}</span>{note}</p>
      <h1 class="pub-title">{title}</h1>
      <p class="authors">{format_authors(p, data['name'])}</p>
      <div class="pub-links" aria-label="Resources for {title_attr}">{links}</div>
    </article>
    {legend}
    <section class="paper-abstract" aria-labelledby="abstract-title">
      <h2 id="abstract-title">Abstract</h2>
      <p>{escape(p['abstract'])}</p>
    </section>
  </main>
  <footer class="site-footer"><div class="wrap footer-inner"><p><a href="{PUBLIC_BASE}">{name}</a></p><a href="{pdf_url}">Download PDF ↗</a></div></footer>
</body>
</html>
'''


def advisor_text(text, advisor):
    """Link the advisor in prose without accepting raw HTML in the content."""
    return link(advisor).join(escape(part) for part in text.split(advisor['label']))


def render(data):
    validate(data)
    name = escape(data['name'])
    email = escape(data['email'], quote=True)
    biography = '\n        '.join(f'<p class="bio">{advisor_text(p, data["advisor"])}</p>' for p in data['bio'])
    links = ''.join(link(item) for item in data['links'])
    news = '\n'.join(f'<div class="news-row"><time>{escape(n["date"])}</time><p>{escape(n["text"])}</p></div>' for n in data['news'][:RECENT_UPDATE_LIMIT])
    research = '\n'.join(f'<article><h3>{escape(r["title"])}</h3><p>{escape(r["text"])}</p></article>' for r in data['research'])
    ordered = sorted(data['publications'], key=lambda p: p['id'] not in LEAD_PAPERS)
    publications = '\n'.join(publication(p, data['name']) for p in ordered)
    preprints = ''
    if data.get('preprints'):
        entries = '\n'.join(publication(p, data['name']) for p in data['preprints'])
        marks = [m for ok, m in ((any(p['equal'] for p in data['preprints']), '* Equal contribution'),
                                 (any(p['corresponding'] for p in data['preprints']), '† Corresponding author')) if ok]
        legend = f"<p>{' · '.join(marks)}</p>" if marks else ''
        preprints = f'''<section class="section" id="preprints" aria-labelledby="preprints-title">
      <div class="section-heading"><h2 id="preprints-title">Preprints</h2>{legend}</div>
      <ol class="publications">{entries}</ol>
    </section>'''
    experience = '\n'.join(f'<article class="experience-item"><time>{escape(e["period"])}</time><h3>{escape(e["institution"])}</h3><p>{advisor_text(e["detail"], data["advisor"])}</p></article>' for e in data['experience'])
    service = '\n'.join(f'<article class="service-item"><h3>{escape(s["title"])}</h3><p>{escape(s["text"])}</p></article>' for s in data['service'])
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{escape(data['description'], quote=True)}">
  <meta name="google-site-verification" content="itoAx4IxX-QdgJkT_2EcQEB_0vKoxqswbeWwVyIt-go" />
  <meta name="theme-color" content="#fcfbf7">
  <title>{name} | Data Security &amp; Privacy</title>
  <link rel="stylesheet" href="assets/style.css">
  <link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
  <script defer src="https://cloud.umami.is/script.js" data-website-id="553f7ed7-708c-45b0-8aff-ea6aa9646c4f" data-domains="xinlecao.github.io" data-exclude-search="true" data-exclude-hash="true" data-do-not-track="true"></script>
</head>
<body id="top">
  <a class="skip" href="#main">Skip to content</a>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="wordmark" href="#about" aria-label="{name}">{MONOGRAM}</a>
      <nav aria-label="Main navigation">
        <a href="#about">About</a><a href="#publications">Publications</a>
        {'<a href="#preprints">Preprints</a>' if preprints else ''}
        <a href="#news">Updates</a>
        <a href="#research">Research</a><a href="#experience">Experience</a>
        <a href="#service">Service</a>
      </nav>
    </div>
  </header>
  <main class="wrap" id="main">
    <section class="profile" id="about" aria-labelledby="profile-title">
      <div class="profile-text">
        <h1 id="profile-title">{name}<span class="name-zh" lang="zh-Hans">{escape(data['name_zh'])}</span></h1>
        <p class="position">{escape(data['role']).replace(' · ', '<span> · </span><wbr>')}</p>
      </div>
      <div class="frontispiece">
        <img class="portrait" src="assets/portrait.png" width="190" height="190" alt="Xinle Cao" fetchpriority="high">
      </div>
      <div class="profile-bio">
        {biography}
      </div>
      <div class="profile-links" role="group" aria-label="Academic links"><a class="email" href="mailto:{email}"><svg width="17" height="14" viewBox="0 0 18 14" fill="none" stroke="currentColor" stroke-width="1.3" aria-hidden="true"><rect x="1" y="1" width="16" height="12" rx="2"/><path d="m2 2 7 6 7-6"/></svg>{email}</a>{links}</div>
    </section>
    <section class="news" id="news" aria-labelledby="news-title">
      <h2 id="news-title">Recent updates</h2>
      <div class="news-list">{news}</div>
    </section>
    <section class="section" id="publications" aria-labelledby="publications-title">
      <div class="section-heading"><h2 id="publications-title">Selected publications</h2><p>* Equal contribution · † Corresponding author</p></div>
      <ol class="publications">{publications}</ol>
    </section>
    {preprints}
    <section class="section" id="research" aria-labelledby="research-title">
      <div class="section-heading"><h2 id="research-title">Research interests</h2></div>
      <div class="research-grid">{research}</div>
    </section>
    <div class="lower-grid">
      <section class="section" id="experience" aria-labelledby="experience-title">
        <div class="section-heading"><h2 id="experience-title">Experience &amp; education</h2></div>
        {experience}
      </section>
      <section class="section" id="service" aria-labelledby="service-title">
        <div class="section-heading"><h2 id="service-title">Academic service</h2></div>
        {service}
        <div class="service-item contact-note"><h3>Contact</h3><p>For research discussions and potential collaborations,<br><a href="mailto:{email}">{email}</a>.</p></div>
      </section>
    </div>
  </main>
  <footer class="site-footer"><div class="wrap footer-inner"><p>Last updated {escape(data['updated'])}</p><a href="#top">Back to top ↑</a></div></footer>
</body>
</html>
'''


def main():
    data = json.loads((ROOT / 'content/profile.json').read_text(encoding='utf-8'))
    html = render(data)
    for asset in ('portrait.png', 'style.css', 'favicon.svg', 'lakeside.svg'):
        if not (ROOT / 'site/assets' / asset).is_file():
            raise FileNotFoundError(f'Missing public asset: {asset}')
    (ROOT / 'site/index.html').write_text(html, encoding='utf-8')
    urls = [PUBLIC_BASE]
    for p in data['publications'] + data.get('preprints', []):
        if p.get('page'):
            target = ROOT / 'site' / p['page']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render_paper_page(p, data), encoding='utf-8')
            urls.append(safe_url(PUBLIC_BASE + p['page']))
    entries = ''.join(f'  <url><loc>{escape(url)}</loc></url>\n' for url in urls)
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               f'{entries}</urlset>\n')
    (ROOT / 'site/sitemap.xml').write_text(sitemap, encoding='utf-8')
    print(f'Built site/index.html with {len(data["publications"])} selected publications and {len(urls)-1} citation pages.')


if __name__ == '__main__':
    main()

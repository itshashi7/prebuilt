import sys, re, time
SITE = sys.argv[1]
V = time.strftime("%Y%m%d%H%M")

p = SITE + '/index.html'; t = open(p, encoding='utf-8').read()
t = re.sub(r'css/site\.css(\?v=\w+)?', f'css/site.css?v={V}', t)
t = re.sub(r'js/(main|viewer|plan|config|glide|orb|walkvideo)\.js(\?v=\w+)?', lambda m: f'js/{m.group(1)}.js?v={V}', t)   # incl. modulepreload links
open(p, 'w', encoding='utf-8').write(t)

p = SITE + '/js/main.js'; t = open(p, encoding='utf-8').read()
t = re.sub(r'from "\./(viewer|plan|config|glide|orb|walkvideo)\.js(\?v=\w+)?"', lambda m: f'from "./{m.group(1)}.js?v={V}"', t)
t = t.replace('fetch("data/layout.json")', 'fetch("data/layout.json", { cache: "no-cache" })')
t = t.replace('fetch("data/panos.json")', 'fetch("data/panos.json", { cache: "no-cache" })')
t = t.replace('const r = await fetch("data/intro.json");', 'const r = await fetch("data/intro.json", { cache: "no-cache" });')
open(p, 'w', encoding='utf-8').write(t)
print("version", V)

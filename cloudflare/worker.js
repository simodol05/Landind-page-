// Worker che serve il sito statico leggendo i file da Workers KV.
// I file vengono caricati da tools/pubblica-cloudflare.sh.

const TIPI = {
  html: "text/html; charset=utf-8",
  css: "text/css; charset=utf-8",
  js: "text/javascript; charset=utf-8",
  svg: "image/svg+xml",
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  webp: "image/webp",
  avif: "image/avif",
  ico: "image/x-icon",
  woff2: "font/woff2",
  woff: "font/woff",
  pdf: "application/pdf",
  txt: "text/plain; charset=utf-8",
  json: "application/json",
};

function intestazioni(chiave) {
  const est = chiave.split(".").pop().toLowerCase();
  const h = new Headers({ "Content-Type": TIPI[est] || "application/octet-stream" });
  if (chiave.startsWith("assets/img/") || chiave.startsWith("assets/fonts/") || chiave.startsWith("guida/fonts/")) {
    h.set("Cache-Control", "public, max-age=31536000, immutable");
  } else if (est === "html") {
    h.set("Cache-Control", "public, max-age=0, must-revalidate");
    h.set("X-Content-Type-Options", "nosniff");
    h.set("Referrer-Policy", "strict-origin-when-cross-origin");
  } else {
    h.set("Cache-Control", "public, max-age=3600");
  }
  return h;
}

export default {
  async fetch(request, env) {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Metodo non consentito", { status: 405, headers: { Allow: "GET, HEAD" } });
    }
    const url = new URL(request.url);
    if (url.protocol === "http:" && url.hostname.endsWith("ilrusticosuite.it")) {
      return Response.redirect("https://ilrusticosuite.it" + url.pathname + url.search, 301);
    }
    if (url.hostname === "www.ilrusticosuite.it") {
      return Response.redirect("https://ilrusticosuite.it" + url.pathname + url.search, 301);
    }
    let percorso = decodeURIComponent(url.pathname).replace(/^\/+/, "");

    // Cartelle senza barra finale: reindirizza come fa un hosting statico.
    if (percorso && !percorso.endsWith("/") && !percorso.includes(".")) {
      const indice = await env.FILES.get(percorso + "/index.html", "stream");
      if (indice) return Response.redirect(url.origin + "/" + percorso + "/" + url.search, 301);
    }

    const chiave = percorso === "" || percorso.endsWith("/") ? percorso + "index.html" : percorso;
    const corpo = await env.FILES.get(chiave, "stream");
    if (!corpo) {
      return new Response("Pagina non trovata", { status: 404, headers: { "Content-Type": "text/plain; charset=utf-8" } });
    }
    return new Response(request.method === "HEAD" ? null : corpo, { headers: intestazioni(chiave) });
  },
};

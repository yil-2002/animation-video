// SIROAT ESHIGI – kunlik reel uchun ishonchli soat.
// GitHub'ning o'z "schedule"i bu repoda soatlab kechikadi yoki umuman ishlamaydi, Cloudflare Cron esa aniq.
// Cron (UTC): "15 3 * * *" (06:15 Moskva) va zaxira "15 6 * * *" (09:15) – workflow kuniga faqat 1 ta reel yasaydi.
// Secret: GH_TOKEN = fine-grained token, faqat yil-2002/animation-video, "Actions: Read and write".

const REPO = "yil-2002/animation-video";
const WORKFLOW = "reel.yml";

async function dispatch(env, inputs = { auto: "1" }) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "siroat-eshigi-cron",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ ref: "main", inputs }),
  });
  return `${r.status} ${r.status === 204 ? "ok" : await r.text()}`;
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(dispatch(env).then((s) => console.log("dispatch", s)));
  },
  // brauzerda Worker manzilini ochib tekshirish mumkin: https://<worker>.workers.dev/?run=1
  async fetch(req, env) {
    const u = new URL(req.url);
    // Flow buyurtmasi: ?flow=3 -> 3 ta reel rasmini Mac'da hozir chizdirish
    const flow = u.searchParams.get("flow");
    if (flow && /^[0-9]{1,2}$/.test(flow)) return new Response("flow: " + (await dispatch(env, { flow })));
    if (u.searchParams.get("run") !== "1") return new Response("SIROAT ESHIGI cron: ?run=1 bilan sinab ko'ring");
    return new Response("dispatch: " + (await dispatch(env)));
  },
};

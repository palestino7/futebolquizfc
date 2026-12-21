// Despertador pontual do Futebol Quiz FC (Cloudflare Workers, plano gratis).
// O agendamento do GitHub atrasa ou pula execucoes; aqui a Cloudflare chama o GitHub na hora certa
// ("workflow_dispatch" roda em segundos). O cron do GitHub continua como reserva.
// A chave do GitHub (GITHUB_TOKEN) fica guardada como segredo na Cloudflare, nunca no codigo.

const REPO = "palestino7/futebolquizfc";

export default {
  async scheduled(_event, env, ctx) {
    ctx.waitUntil(
      fetch(`https://api.github.com/repos/${REPO}/actions/workflows/rodada.yml/dispatches`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${env.GITHUB_TOKEN}`,
          Accept: "application/vnd.github+json",
          "X-GitHub-Api-Version": "2022-11-28",
          "User-Agent": "futebolquizfc-despertador",
        },
        body: JSON.stringify({ ref: "main" }),
      }).then(async (r) => {
        if (r.status !== 204) throw new Error(`GitHub respondeu ${r.status}: ${(await r.text()).slice(0, 200)}`);
      }),
    );
  },
};

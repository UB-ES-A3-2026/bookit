import api from "./api.js";

// Devolucions que han d'arribar a la biblioteca, de la més antiga a la més nova
// (US9, docs/api-prestecs.md).
export async function llistaDevolucionsBiblioteca() {
  const resposta = await api.get("/prestecs/biblioteca/devolucions/");
  return resposta.data;
}

// Marca que la biblioteca ha rebut els llibres: es tanquen els préstecs i els
// exemplars tornen a l'estoc. Retorna la devolució en estat `rebuda`.
export async function marcaDevolucioRebuda(id) {
  const resposta = await api.post(`/prestecs/biblioteca/devolucions/${id}/rebuda/`);
  return resposta.data;
}

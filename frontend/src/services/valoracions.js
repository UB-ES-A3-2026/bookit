import api from "./api.js";

// Fitxa i valoracions d'un llibre (US32). Contracte a docs/api-valoracions.md.

export async function obtenirFitxaLlibre(llibreId) {
  const resposta = await api.get(`/cataleg/llibres/${llibreId}/`);
  return resposta.data;
}

export async function valoraLlibre(llibreId, puntuacio) {
  const resposta = await api.put(`/cataleg/llibres/${llibreId}/valoracio/`, { puntuacio });
  return { data: resposta.data, status: resposta.status };
}

export async function treuValoracio(llibreId) {
  await api.delete(`/cataleg/llibres/${llibreId}/valoracio/`);
}

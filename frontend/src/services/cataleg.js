import api from "./api.js";

// Una pàgina del catàleg públic, en ordre alfabètic, per a la pantalla d'inici (US22).
// Sense text de cerca, GET /api/cataleg/llibres/ retorna tots els llibres paginats.
export async function llistaLlibresInici(pagina = 1) {
  const resposta = await api.get("/cataleg/llibres/", { params: { page: pagina } });
  return resposta.data;
}

// Afegeix un llibre al catàleg de la biblioteca i en retorna les dades desades.
export async function afegeixLlibre(dades) {
  const resposta = await api.post("/cataleg/biblioteca/llibres/", dades);
  return resposta.data;
}

// Llibres del catàleg de la biblioteca que ha iniciat sessió (docs/api-cataleg.md).
// El client de api.js hi afegeix el token de la sessió.
export async function llistaCataleg() {
  const resposta = await api.get("/cataleg/biblioteca/llibres/");
  return resposta.data;
}

export async function editaLlibre(id, dades) {
  const resposta = await api.patch(`/cataleg/biblioteca/llibres/${id}/`, dades);
  return resposta.data;
}

export async function actualitzaExemplars(id, exemplars) {
  const resposta = await api.patch(
    `/cataleg/biblioteca/llibres/${id}/exemplars/`,
    { exemplars },
  );
  return resposta.data;
}

export async function retiraLlibre(id) {
  await api.delete(`/cataleg/biblioteca/llibres/${id}/`);
}

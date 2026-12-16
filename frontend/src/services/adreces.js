import api from "./api.js";

const RUTA_ADRECES = "/usuaris/adreces/";

export async function llistaAdreces() {
  const resposta = await api.get(RUTA_ADRECES);
  return resposta.data;
}

export async function afegeixAdreca(dades) {
  const resposta = await api.post(RUTA_ADRECES, dades);
  return resposta.data;
}

export async function editaAdreca(id, dades) {
  const resposta = await api.patch(`${RUTA_ADRECES}${id}/`, dades);
  return resposta.data;
}

export async function marcaAdrecaPredeterminada(id) {
  const resposta = await api.post(`${RUTA_ADRECES}${id}/predeterminada/`, {});
  return resposta.data;
}

export async function suprimeixAdreca(id) {
  await api.delete(`${RUTA_ADRECES}${id}/`);
}

// Escriu una adreça desada com a text, en el mateix format que fa servir el
// backend per a les comandes i les devolucions (US33).
export function textAdreca(adreca) {
  return `${adreca.carrer}, ${adreca.pis}, ${adreca.codi_postal} ${adreca.municipi}`;
}

// Retorna l'adreça predeterminada de l'usuari com a text, o "" si no en té o
// no s'ha pogut consultar. Qui la fa servir recorre llavors a la del perfil.
export async function adrecaPredeterminada() {
  try {
    const adreces = await llistaAdreces();
    const predeterminada = Array.isArray(adreces)
      ? adreces.find((adreca) => adreca.predeterminada)
      : undefined;
    return predeterminada ? textAdreca(predeterminada) : "";
  } catch {
    return "";
  }
}

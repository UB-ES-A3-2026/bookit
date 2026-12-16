// Textos de les valoracions d'un llibre, compartits per la cerca i la fitxa.

export function textValoracions(llibre) {
  if (!llibre?.nombre_valoracions) {
    return "Sense valoracions";
  }
  const mitjana = Number(llibre.mitjana_valoracions).toLocaleString("ca", {
    maximumFractionDigits: 1,
  });
  const valoracions =
    llibre.nombre_valoracions === 1 ? "1 valoració" : `${llibre.nombre_valoracions} valoracions`;
  return `${mitjana} de 5 · ${valoracions}`;
}

export function textEstrelles(puntuacio) {
  return puntuacio === 1 ? "1 estrella" : `${puntuacio} estrelles`;
}

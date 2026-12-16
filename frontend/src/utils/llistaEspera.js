import { ref } from "vue";
import { apuntaLlistaEspera } from "../services/biblioteques.js";

export const MISSATGE_APUNTAT =
  "T'has apuntat a la llista d'espera d'aquest llibre. T'avisarem quan torni a estar disponible.";
export const MISSATGE_JA_APUNTAT = "Ja estaves apuntat a la llista d'espera d'aquest llibre.";
export const ERROR_LLISTA_ESPERA = "No s'ha pogut apuntar a la llista d'espera. Torna-ho a provar.";

/**
 * Estat dels botons "Apuntar-me a la llista d'espera" d'una llista de llibres (US30-T5).
 *
 * Per a cada llibre guarda si s'està apuntant, si ja hi és, el missatge de
 * confirmació i l'error de l'API.
 */
export function useLlistaEspera() {
  const apuntats = ref([]);
  const apuntant = ref([]);
  const missatges = ref({});
  const errors = ref({});

  async function apunta(id) {
    if (apuntats.value.includes(id) || apuntant.value.includes(id)) {
      return;
    }

    apuntant.value = [...apuntant.value, id];
    errors.value = { ...errors.value, [id]: "" };

    try {
      const resposta = await apuntaLlistaEspera(id);
      missatges.value = {
        ...missatges.value,
        [id]: resposta.status === 200 ? MISSATGE_JA_APUNTAT : MISSATGE_APUNTAT,
      };
      apuntats.value = [...apuntats.value, id];
    } catch (error) {
      errors.value = {
        ...errors.value,
        [id]: error.response?.data?.detail ?? ERROR_LLISTA_ESPERA,
      };
    } finally {
      apuntant.value = apuntant.value.filter((actual) => actual !== id);
    }
  }

  function textBoto(id) {
    if (apuntats.value.includes(id)) {
      return "Apuntat a la llista d'espera";
    }
    return apuntant.value.includes(id) ? "Apuntant..." : "Apuntar-me a la llista d'espera";
  }

  function desactivat(id) {
    return apuntats.value.includes(id) || apuntant.value.includes(id);
  }

  return { apunta, textBoto, desactivat, missatges, errors };
}

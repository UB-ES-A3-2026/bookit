<script setup>
import { onMounted, ref } from "vue";
import LayoutCompte from "../components/LayoutCompte.vue";
import { useSessioStore } from "../stores/sessio.js";
import {
  cancellaDevolucio,
  llistaPrestecs,
  programaDevolucio,
} from "../services/prestecs.js";
import { adrecaPredeterminada } from "../services/adreces.js";

const sessio = useSessioStore();

const prestecs = ref([]);
const carregant = ref(true);
const error = ref("");

// Devolució (US9): només hi ha un formulari obert alhora, el del préstec `obert`.
const CONFIRMACIO_CANCELACIO = "Segur que vols cancel·lar la devolució?";
const obert = ref(null);
const tipus = ref("biblioteca");
const adreca = ref("");
const enviant = ref(false);
const errorFormulari = ref("");
const cancelant = ref({});
const errorsCancel = ref({});

// Adreça predeterminada de l'usuari (US33). Si no en té, es fa servir la del perfil.
const predeterminada = ref("");

function adrecaPerDefecte() {
  return predeterminada.value || (sessio.usuari?.adreca ?? sessio.usuari?.address ?? "");
}

function obreFormulari(prestec) {
  obert.value = prestec.id;
  tipus.value = "biblioteca";
  adreca.value = adrecaPerDefecte();
  errorFormulari.value = "";
}

function tancaFormulari() {
  obert.value = null;
  errorFormulari.value = "";
}

function primerError(dades) {
  for (const camp of ["prestecs", "tipus", "adreca_recollida", "detail"]) {
    const valor = dades?.[camp];
    if (typeof valor === "string") return valor;
    if (Array.isArray(valor) && valor.length > 0) return valor[0];
  }
  return "";
}

async function confirmaDevolucio(prestec) {
  if (tipus.value === "domicili" && !adreca.value.trim() && !adrecaPerDefecte().trim()) {
    errorFormulari.value = "Indica l'adreça on s'han de recollir els llibres.";
    return;
  }

  enviant.value = true;
  errorFormulari.value = "";
  try {
    const devolucio = await programaDevolucio({
      prestecs: [prestec.id],
      tipus: tipus.value,
      adreca_recollida: tipus.value === "domicili" ? adreca.value.trim() : "",
    });
    prestec.devolucio = { id: devolucio.id, tipus: devolucio.tipus, estat: devolucio.estat };
    tancaFormulari();
  } catch (errorPeticio) {
    errorFormulari.value =
      primerError(errorPeticio.response?.data) ||
      "No s'ha pogut programar la devolució. Torna-ho a provar.";
  } finally {
    enviant.value = false;
  }
}

async function cancellaLaDevolucio(prestec) {
  if (!window.confirm(CONFIRMACIO_CANCELACIO)) {
    return;
  }

  const id = prestec.devolucio.id;
  cancelant.value = { ...cancelant.value, [prestec.id]: true };
  errorsCancel.value = { ...errorsCancel.value, [prestec.id]: "" };
  try {
    await cancellaDevolucio(id);
    // Una devolució pot portar més d'un préstec: tots tornen a quedar sense devolució.
    for (const actual of prestecs.value) {
      if (actual.devolucio?.id === id) actual.devolucio = null;
    }
  } catch (errorPeticio) {
    errorsCancel.value = {
      ...errorsCancel.value,
      [prestec.id]:
        primerError(errorPeticio.response?.data) ||
        "No s'ha pogut cancel·lar la devolució. Torna-ho a provar.",
    };
  } finally {
    cancelant.value = { ...cancelant.value, [prestec.id]: false };
  }
}

function textDevolucio(prestec) {
  const { tipus: tipusDevolucio, estat } = prestec.devolucio;
  if (estat === "recollida") {
    return "El repartidor ja ha recollit el llibre i el porta a la biblioteca.";
  }
  if (tipusDevolucio === "domicili") {
    return "Devolució programada: un repartidor passarà a recollir el llibre per casa teva.";
  }
  return `Devolució programada: porta el llibre a ${prestec.biblioteca.nom}.`;
}

function formatData(data) {
  const [any, mes, dia] = data.split("-");
  return `${dia}/${mes}/${any}`;
}

async function carregaPrestecs() {
  carregant.value = true;
  error.value = "";
  try {
    prestecs.value = await llistaPrestecs();
  } catch {
    error.value = "No s'han pogut carregar els llibres en préstec.";
  } finally {
    carregant.value = false;
  }
}

async function carregaAdrecaPredeterminada() {
  const adrecaPerfil = adrecaPerDefecte();
  predeterminada.value = await adrecaPredeterminada();
  // Si el formulari ja era obert amb l'adreça del perfil, es posa la predeterminada.
  if (obert.value !== null && adreca.value === adrecaPerfil) {
    adreca.value = adrecaPerDefecte();
  }
}

onMounted(() => {
  carregaPrestecs();
  carregaAdrecaPredeterminada();
});
</script>

<template>
  <LayoutCompte
    titol="Els meus préstecs"
    apartat="Préstecs"
    descripcio="Consulta els llibres que tens i fins quan els pots tenir."
  >
    <section class="prestecs-content">
      <p v-if="carregant" class="estat" role="status">
        Carregant els préstecs...
      </p>

      <div v-else-if="error" class="estat estat-error" role="alert">
        <p>{{ error }}</p>
        <button type="button" class="secondary-button" @click="carregaPrestecs">
          Tornar-ho a provar
        </button>
      </div>

      <p v-else-if="prestecs.length === 0" class="estat">
        No tens cap llibre en préstec
      </p>

      <ul v-else class="llista-prestecs" aria-label="Llibres en préstec">
        <li
          v-for="prestec in prestecs"
          :key="prestec.id"
          class="prestec"
          :class="{ 'prestec-superat': prestec.termini_superat }"
        >
          <img
            v-if="prestec.llibre.portada"
            class="portada"
            :src="prestec.llibre.portada"
            :alt="`Portada de ${prestec.llibre.titol}`"
          />
          <div v-else class="portada portada-buida" aria-hidden="true">
            {{ prestec.llibre.titol.charAt(0) }}
          </div>

          <div class="dades-prestec">
            <h2>{{ prestec.llibre.titol }}</h2>
            <p class="autor">{{ prestec.llibre.autor }}</p>
            <p class="biblioteca">{{ prestec.biblioteca.nom }}</p>
            <dl>
              <div>
                <dt>Prestat el</dt>
                <dd>{{ formatData(prestec.data_inici) }}</dd>
              </div>
              <div>
                <dt>Data límit</dt>
                <dd>{{ formatData(prestec.data_limit) }}</dd>
              </div>
            </dl>
            <p v-if="prestec.termini_superat" class="avis-superat" role="alert">
              Termini de devolució superat
            </p>

            <div v-if="prestec.devolucio" class="devolucio">
              <p class="estat-devolucio">{{ textDevolucio(prestec) }}</p>
              <button
                v-if="prestec.devolucio.estat === 'programada'"
                type="button"
                class="secondary-button cancel-devolucio"
                :disabled="cancelant[prestec.id]"
                @click="cancellaLaDevolucio(prestec)"
              >
                {{ cancelant[prestec.id] ? "Cancel·lant..." : "Cancel·lar la devolució" }}
              </button>
              <p v-if="errorsCancel[prestec.id]" class="error-devolucio" role="alert">
                {{ errorsCancel[prestec.id] }}
              </p>
            </div>
          </div>

          <button
            v-if="!prestec.devolucio && obert !== prestec.id"
            type="button"
            class="return-button"
            @click="obreFormulari(prestec)"
          >
            Programar la devolució
          </button>

          <form
            v-if="obert === prestec.id"
            class="formulari-devolucio"
            :aria-label="`Programar la devolució de ${prestec.llibre.titol}`"
            @submit.prevent="confirmaDevolucio(prestec)"
          >
            <fieldset class="opcions">
              <legend>Com vols tornar el llibre?</legend>
              <label>
                <input v-model="tipus" type="radio" name="tipus-devolucio" value="biblioteca" />
                <span>
                  <strong>El porto a la biblioteca</strong>
                  <small>{{ prestec.biblioteca.nom }}</small>
                </span>
              </label>
              <label>
                <input v-model="tipus" type="radio" name="tipus-devolucio" value="domicili" />
                <span>
                  <strong>Que me'l vinguin a recollir a casa</strong>
                  <small>Un repartidor el portarà a la biblioteca</small>
                </span>
              </label>
            </fieldset>

            <label v-if="tipus === 'domicili'" class="camp-adreca">
              Adreça de recollida
              <input v-model="adreca" type="text" autocomplete="street-address" />
            </label>

            <p v-if="errorFormulari" class="error-devolucio" role="alert">
              {{ errorFormulari }}
            </p>

            <div class="accions-formulari">
              <button type="submit" class="return-button" :disabled="enviant">
                {{ enviant ? "Programant..." : "Confirmar la devolució" }}
              </button>
              <button
                type="button"
                class="secondary-button"
                :disabled="enviant"
                @click="tancaFormulari"
              >
                Tornar
              </button>
            </div>
          </form>
        </li>
      </ul>
    </section>
  </LayoutCompte>
</template>

<style scoped>
.secondary-button,
.return-button {
  padding: 0.65rem 1.1rem;
  border-radius: 0.55rem;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

.return-button:not(:disabled) {
  border: 0;
  color: #fff;
  background: #980000;
}

.return-button:disabled {
  border: 1px solid #cfc3b3;
  color: #84786c;
  background: #ece5da;
  cursor: default;
}

.prestecs-content {
  min-width: 0;
}

.estat {
  padding: 1.5rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.75rem;
  background: #fffdf8;
}

.estat-error {
  color: #870000;
}

.estat-error p {
  margin: 0 0 1rem;
}

.secondary-button {
  border: 1px solid #dfd1bd;
  color: #241914;
  background: #fff;
}

.llista-prestecs {
  display: grid;
  gap: 1rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.prestec {
  display: grid;
  grid-template-columns: 100px 1fr auto;
  align-items: center;
  gap: 1.25rem;
  padding: 1rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.9rem;
  background: #fffdf8;
}

.prestec-superat {
  border-color: #b73535;
  background: #fff7f3;
}

.portada {
  width: 100px;
  aspect-ratio: 2 / 3;
  border-radius: 0.4rem;
  object-fit: cover;
}

.portada-buida {
  display: grid;
  place-items: center;
  color: #fffdf8;
  background: #980000;
  font-family: Georgia, serif;
  font-size: 2rem;
  font-weight: 700;
}

.dades-prestec h2 {
  margin: 0;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.2rem;
}

.autor,
.biblioteca {
  margin: 0.35rem 0 0;
  color: #4d4541;
}

dl {
  display: flex;
  gap: 2rem;
  margin: 0.8rem 0 0;
}

dl div {
  display: grid;
  gap: 0.15rem;
}

dt {
  color: #7a6d62;
  font-size: 0.75rem;
  font-weight: 700;
}

dd {
  margin: 0;
  font-weight: 700;
}

.avis-superat {
  margin: 0.75rem 0 0;
  color: #870000;
  font-weight: 800;
}

.devolucio {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  margin-top: 0.9rem;
}

.estat-devolucio {
  margin: 0;
  padding: 0.45rem 0.75rem;
  border-radius: 0.5rem;
  color: #2f4a1f;
  background: #eef4e6;
  font-weight: 700;
}

.error-devolucio {
  flex-basis: 100%;
  margin: 0;
  color: #870000;
  font-weight: 700;
}

.formulari-devolucio {
  display: grid;
  grid-column: 1 / -1;
  gap: 0.9rem;
  padding-top: 1rem;
  border-top: 1px solid #dfd1bd;
}

.opcions {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 0.75rem;
  margin: 0;
  padding: 0;
  border: 0;
}

.opcions legend {
  margin-bottom: 0.6rem;
  font-weight: 800;
}

.opcions label {
  display: flex;
  align-items: flex-start;
  gap: 0.6rem;
  padding: 0.75rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.6rem;
  background: #fff;
  cursor: pointer;
}

.opcions span {
  display: grid;
  gap: 0.2rem;
}

.opcions small {
  color: #7a6d62;
}

.camp-adreca {
  display: grid;
  gap: 0.35rem;
  font-weight: 700;
}

.camp-adreca input {
  padding: 0.6rem 0.75rem;
  border: 1px solid #cfc3b3;
  border-radius: 0.5rem;
  font: inherit;
}

.accions-formulari {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

@media (max-width: 650px) {
  .prestec {
    grid-template-columns: 75px 1fr;
  }

  .portada {
    width: 75px;
  }

  .return-button {
    grid-column: 1 / -1;
  }

  dl {
    flex-direction: column;
    gap: 0.5rem;
  }
}
</style>

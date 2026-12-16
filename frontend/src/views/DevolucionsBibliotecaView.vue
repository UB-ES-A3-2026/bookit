<script setup>
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import CapcaleraApp from "../components/CapcaleraApp.vue";
import {
  llistaDevolucionsBiblioteca,
  marcaDevolucioRebuda,
} from "../services/devolucionsBiblioteca.js";
import { formataData, formataDia } from "../utils/comandes.js";

const router = useRouter();

const devolucions = ref([]);
const carregant = ref(true);
const error = ref("");
const marcant = ref(null);
const errors = ref({});
const missatgeRebuda = ref("");

// Una recollida a casa no es pot rebre fins que el repartidor ha recollit els llibres.
function esperaRepartidor(devolucio) {
  return devolucio.tipus === "domicili" && devolucio.estat === "programada";
}

function textTipus(devolucio) {
  return devolucio.tipus === "domicili"
    ? "Els porta un repartidor"
    : "L'usuari els porta a la biblioteca";
}

function textEstat(devolucio) {
  if (devolucio.estat === "recollida") {
    return "Recollida pel repartidor";
  }
  return esperaRepartidor(devolucio) ? "Pendent de recollir" : "Programada";
}

async function carregaDevolucions({ silenciosa = false } = {}) {
  if (!silenciosa) {
    carregant.value = true;
    error.value = "";
  }

  try {
    devolucions.value = await llistaDevolucionsBiblioteca();
  } catch (errorPeticio) {
    if (silenciosa) {
      return;
    }
    if (errorPeticio.response?.status === 403) {
      router.push({ name: "home" });
      return;
    }
    error.value = "No s'han pogut carregar les devolucions. Torna-ho a provar més tard.";
  } finally {
    carregant.value = false;
  }
}

function textError(errorPeticio) {
  const estat = errorPeticio.response?.status;
  const detall = errorPeticio.response?.data?.detail;
  if (estat === 409 && typeof detall === "string") {
    return detall;
  }
  if (estat === 404) {
    return "Aquesta devolució ja no existeix.";
  }
  return "No s'ha pogut marcar la devolució com a rebuda. Torna-ho a provar més tard.";
}

async function marcaRebuda(devolucio) {
  if (marcant.value !== null) {
    return;
  }
  marcant.value = devolucio.id;
  missatgeRebuda.value = "";
  const actuals = { ...errors.value };
  delete actuals[devolucio.id];
  errors.value = actuals;

  try {
    await marcaDevolucioRebuda(devolucio.id);
    // Una devolució rebuda ja no és pendent: surt de la llista.
    devolucions.value = devolucions.value.filter((actual) => actual.id !== devolucio.id);
    missatgeRebuda.value = `Devolució ${devolucio.id} rebuda: els llibres tornen a estar disponibles.`;
  } catch (errorPeticio) {
    const estat = errorPeticio.response?.status;
    if (estat === 403) {
      router.push({ name: "home" });
      return;
    }
    errors.value = { ...errors.value, [devolucio.id]: textError(errorPeticio) };
    // Amb un 409 o un 404 la llista que es veu està desfasada: es torna a demanar.
    if (estat === 409 || estat === 404) {
      await carregaDevolucions({ silenciosa: true });
    }
  } finally {
    marcant.value = null;
  }
}

onMounted(() => carregaDevolucions());
</script>

<template>
  <main class="devolucions-page">
    <CapcaleraApp />

    <section class="devolucions-content">
      <p class="eyebrow">Espai de biblioteca</p>
      <h1>Devolucions pendents</h1>
      <p class="description">
        Els llibres que els usuaris tornen a la teva biblioteca, de la devolució més antiga a la
        més nova. Marca-les com a rebudes quan tinguis els llibres.
      </p>

      <p v-if="missatgeRebuda" class="missatge-rebuda" role="status">{{ missatgeRebuda }}</p>

      <p v-if="carregant" class="estat" role="status">Carregant les devolucions...</p>

      <div v-else-if="error" class="estat estat-error" role="alert">
        <p>{{ error }}</p>
        <button type="button" class="secondary-button" @click="carregaDevolucions()">
          Tornar-ho a provar
        </button>
      </div>

      <p v-else-if="devolucions.length === 0" class="estat">
        No tens cap devolució pendent.
      </p>

      <ol v-else class="llista-devolucions" aria-label="Devolucions pendents">
        <li v-for="devolucio in devolucions" :key="devolucio.id" class="devolucio">
          <div class="devolucio-capcalera">
            <h2>Devolució {{ devolucio.id }}</h2>
            <span class="etiqueta" :class="`etiqueta-${devolucio.estat}`">
              {{ textEstat(devolucio) }}
            </span>
          </div>

          <dl class="dades-devolucio">
            <div>
              <dt>Usuari</dt>
              <dd>{{ devolucio.usuari.nom }}</dd>
            </div>
            <div>
              <dt>Com arriba</dt>
              <dd class="tipus-devolucio">{{ textTipus(devolucio) }}</dd>
            </div>
            <div>
              <dt>Programada el</dt>
              <dd>{{ formataDia(devolucio.creada) }}</dd>
            </div>
          </dl>

          <ul class="llibres" :aria-label="`Llibres de la devolució ${devolucio.id}`">
            <li v-for="prestec in devolucio.prestecs" :key="prestec.id">
              <span class="titol">{{ prestec.llibre.titol }}</span>
              <span class="autor"> · {{ prestec.llibre.autor }}</span>
              <span class="data-limit"> · data límit {{ formataData(prestec.data_limit) }}</span>
            </li>
          </ul>

          <p v-if="esperaRepartidor(devolucio)" class="avis-repartidor">
            Encara no la pots rebre: el repartidor no ha recollit els llibres.
          </p>

          <div class="accions-devolucio">
            <button
              v-if="!esperaRepartidor(devolucio)"
              type="button"
              class="primary-button"
              :disabled="marcant !== null"
              @click="marcaRebuda(devolucio)"
            >
              {{ marcant === devolucio.id ? "Marcant..." : "Rebuda" }}
            </button>
            <p v-if="errors[devolucio.id]" class="error-devolucio" role="alert">
              {{ errors[devolucio.id] }}
            </p>
          </div>
        </li>
      </ol>
    </section>
  </main>
</template>

<style scoped>
.devolucions-page {
  min-height: 100svh;
  color: #241914;
  background: #f5ecdc;
}

.devolucions-content {
  max-width: 900px;
  margin: 0 auto;
  padding: 3.5rem 1.25rem;
}

.eyebrow {
  margin: 0 0 0.75rem;
  color: #a00000;
  font-size: 0.75rem;
  font-weight: 800;
  letter-spacing: 0.2em;
  text-transform: uppercase;
}

h1 {
  margin: 0;
  color: #241914;
  font-family: Georgia, "Times New Roman", serif;
  font-size: clamp(2.2rem, 4vw, 2.8rem);
  line-height: 1.15;
  letter-spacing: -0.03em;
}

.description {
  max-width: 34rem;
  margin: 0.75rem 0 2rem;
  color: #4d4541;
  line-height: 1.6;
}

.estat {
  padding: 1.5rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.75rem;
  color: #4d4541;
  background: #fffdf8;
}

.estat-error {
  color: #870000;
}

.estat-error p {
  margin: 0 0 1rem;
}

.secondary-button {
  padding: 0.6rem 1.1rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.55rem;
  color: #241914;
  background: #fff;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

.llista-devolucions {
  display: grid;
  gap: 1rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.devolucio {
  padding: 1.25rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.75rem;
  background: #fffdf8;
}

.devolucio-capcalera {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 0.5rem;
}

.devolucio h2 {
  margin: 0;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.2rem;
}

.etiqueta {
  padding: 0.35rem 0.75rem;
  border-radius: 999px;
  color: #870000;
  background: #f5ecdc;
  font-size: 0.85rem;
  font-weight: 700;
}

.etiqueta-recollida {
  color: #1d5a36;
  background: #e3f0e4;
}

.dades-devolucio {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 2rem;
  margin: 1rem 0;
}

.dades-devolucio dt {
  color: #6b5d52;
  font-size: 0.75rem;
  font-weight: 700;
}

.dades-devolucio dd {
  margin: 0;
  font-weight: 700;
}

.llibres {
  margin: 0;
  padding: 0.75rem 0 0 1.1rem;
  border-top: 1px solid #efe5d6;
}

.autor,
.data-limit {
  color: #4d4541;
}

.avis-repartidor {
  margin: 1rem 0 0;
  color: #6b5d52;
  font-weight: 700;
}

.accions-devolucio {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem 1rem;
  margin-top: 1rem;
}

.accions-devolucio:empty {
  display: none;
}

.primary-button {
  padding: 0.6rem 1.1rem;
  border: 0;
  border-radius: 0.55rem;
  color: #fff;
  background: #980000;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

.primary-button:hover:not(:disabled),
.primary-button:focus-visible {
  background: #740000;
}

.primary-button:disabled {
  opacity: 0.6;
  cursor: wait;
}

.error-devolucio {
  margin: 0;
  color: #870000;
  font-weight: 700;
}

.missatge-rebuda {
  margin: 0 0 1rem;
  padding: 0.85rem 1rem;
  border: 1px solid #b9d8c6;
  border-radius: 0.55rem;
  color: #2d5a43;
  background: #eef8f2;
  font-weight: 700;
}
</style>

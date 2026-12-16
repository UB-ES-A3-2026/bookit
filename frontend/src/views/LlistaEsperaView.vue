<script setup>
import { onMounted, ref } from "vue";
import LayoutCompte from "../components/LayoutCompte.vue";
import { llistaMevaLlistaEspera, surtLlistaEspera } from "../services/biblioteques.js";

const entrades = ref([]);
const carregant = ref(true);
const error = ref("");
const sortint = ref({});
const errors = ref({});

// Mateix format que a "Els meus préstecs", amb el dia en hora local.
function formatData(data) {
  const moment = new Date(data);
  const dia = String(moment.getDate()).padStart(2, "0");
  const mes = String(moment.getMonth() + 1).padStart(2, "0");
  return `${dia}/${mes}/${moment.getFullYear()}`;
}

async function carrega() {
  carregant.value = true;
  error.value = "";
  try {
    entrades.value = await llistaMevaLlistaEspera();
  } catch {
    error.value = "No s'ha pogut carregar la llista d'espera.";
  } finally {
    carregant.value = false;
  }
}

async function surt(entrada) {
  const id = entrada.llibre.id;
  if (sortint.value[id]) {
    return;
  }
  sortint.value = { ...sortint.value, [id]: true };
  errors.value = { ...errors.value, [id]: "" };
  try {
    await surtLlistaEspera(id);
    entrades.value = entrades.value.filter((actual) => actual.llibre.id !== id);
  } catch (errorPeticio) {
    errors.value = {
      ...errors.value,
      [id]:
        errorPeticio.response?.data?.detail ??
        "No s'ha pogut treure el llibre de la llista d'espera. Torna-ho a provar.",
    };
  } finally {
    sortint.value = { ...sortint.value, [id]: false };
  }
}

onMounted(carrega);
</script>

<template>
  <LayoutCompte
    titol="La meva llista d'espera"
    apartat="Llista d'espera"
    descripcio="Els llibres sense estoc als quals t'has apuntat. T'avisarem quan tornin a estar disponibles."
  >
    <section class="espera-content">
      <p v-if="carregant" class="estat" role="status">
        Carregant la llista d'espera...
      </p>

      <div v-else-if="error" class="estat estat-error" role="alert">
        <p>{{ error }}</p>
        <button type="button" class="secondary-button" @click="carrega">
          Tornar-ho a provar
        </button>
      </div>

      <div v-else-if="entrades.length === 0" class="estat">
        <p>No estàs apuntat a la llista d'espera de cap llibre.</p>
        <RouterLink class="secondary-button" :to="{ name: 'home' }">Cercar llibres</RouterLink>
      </div>

      <ul v-else class="llista-espera" aria-label="Llibres de la llista d'espera">
        <li v-for="entrada in entrades" :key="entrada.llibre.id" class="entrada">
          <img
            v-if="entrada.llibre.portada"
            class="portada"
            :src="entrada.llibre.portada"
            :alt="`Portada de ${entrada.llibre.titol}`"
          />
          <div v-else class="portada portada-buida" aria-hidden="true">
            {{ entrada.llibre.titol.charAt(0) }}
          </div>

          <div class="dades">
            <h2>
              <RouterLink :to="{ name: 'detall-llibre', params: { id: entrada.llibre.id } }">
                {{ entrada.llibre.titol }}
              </RouterLink>
            </h2>
            <p class="autor">{{ entrada.llibre.autor }}</p>
            <p class="data">Apuntat el {{ formatData(entrada.data_alta) }}</p>
            <p v-if="errors[entrada.llibre.id]" class="error" role="alert">
              {{ errors[entrada.llibre.id] }}
            </p>
          </div>

          <button
            type="button"
            class="secondary-button"
            :disabled="sortint[entrada.llibre.id]"
            :aria-label="`Sortir de la llista d'espera de ${entrada.llibre.titol}`"
            @click="surt(entrada)"
          >
            {{ sortint[entrada.llibre.id] ? "Sortint..." : "Sortir de la llista" }}
          </button>
        </li>
      </ul>
    </section>
  </LayoutCompte>
</template>

<style scoped>
.espera-content {
  min-width: 0;
}

.estat {
  padding: 1.5rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.75rem;
  background: #fffdf8;
}

.estat p {
  margin: 0 0 1rem;
}

.estat-error {
  color: #870000;
}

.secondary-button {
  display: inline-block;
  padding: 0.65rem 1.1rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.55rem;
  color: #241914;
  background: #fff;
  font: inherit;
  font-weight: 700;
  text-decoration: none;
  cursor: pointer;
}

.secondary-button:disabled {
  color: #84786c;
  cursor: default;
}

.llista-espera {
  display: grid;
  gap: 1rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.entrada {
  display: grid;
  grid-template-columns: 100px 1fr auto;
  align-items: center;
  gap: 1.25rem;
  padding: 1rem;
  border: 1px solid #dfd1bd;
  border-radius: 0.9rem;
  background: #fffdf8;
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

.dades h2 {
  margin: 0;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.2rem;
}

.dades h2 a {
  color: inherit;
}

.autor,
.data {
  margin: 0.35rem 0 0;
  color: #4d4541;
}

.error {
  margin: 0.75rem 0 0;
  color: #870000;
  font-weight: 700;
}

@media (max-width: 640px) {
  .entrada {
    grid-template-columns: 72px 1fr;
  }

  .portada {
    width: 72px;
  }

  .entrada > .secondary-button {
    grid-column: 1 / -1;
  }
}
</style>

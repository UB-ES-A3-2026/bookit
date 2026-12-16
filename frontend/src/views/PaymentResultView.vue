<script setup>
import { onMounted, onUnmounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import LayoutCompte from "../components/LayoutCompte.vue";
import { consultarPagament } from "../services/prestecs.js";
import { useComandaStore } from "../stores/comanda.js";

const route = useRoute();
const router = useRouter();
const comanda = useComandaStore();

const estat = ref("pendent");
const motiu = ref("");
const comandaId = ref(null);
const errorGeneral = ref("");
let temporitzador = null;
let intentant = 0;

async function consultaResultat() {
  const id = route.query.pagament;
  if (!id) {
    estat.value = "error";
    errorGeneral.value =
      "No s'ha pogut identificar el pagament. Torna a les meves comandes.";
    return;
  }

  try {
    const pagament = await consultarPagament(id);
    estat.value = pagament.estat;
    motiu.value = pagament.motiu ?? "";
    comandaId.value = pagament.comanda ?? null;

    if (pagament.estat === "pendent" && intentant < 10) {
      intentant += 1;
      temporitzador = window.setTimeout(consultaResultat, 1500);
      return;
    }

    if (pagament.estat === "pagat") {
      comanda.buidar();
    }
  } catch (error) {
    estat.value = "error";
    errorGeneral.value =
      error.response?.status === 404
        ? "No s'ha pogut trobar aquest pagament."
        : "No s'ha pogut consultar el pagament. Torna-ho a provar.";
  }
}

onMounted(consultaResultat);
onUnmounted(() => {
  if (temporitzador) {
    window.clearTimeout(temporitzador);
  }
});
</script>

<template>
  <LayoutCompte
    titol="Resultat del pagament"
    apartat="Cistella"
    descripcio="Comprovem l'estat del pagament i de la comanda."
  >
    <section class="payment-result">
      <p v-if="estat === 'pendent'" role="status">
        Comprovant el pagament...
      </p>

      <template v-else-if="estat === 'pagat'">
        <h2>Pagament completat</h2>
        <p>
          El pagament s'ha completat i la comanda
          <strong v-if="comandaId">#{{ comandaId }}</strong>
          està registrada.
        </p>
      </template>

      <template v-else-if="estat === 'cancellat'">
        <h2>Pagament cancel·lat</h2>
        <p>{{ motiu || "El pagament no s'ha completat." }}</p>
      </template>

      <template v-else-if="estat === 'fallit'">
        <h2>Pagament fallit</h2>
        <p>{{ motiu || "El pagament no s'ha pogut completar." }}</p>
      </template>

      <template v-else-if="estat === 'retornat'">
        <h2>Pagament retornat</h2>
        <p>{{ motiu || "Se t'ha retornat l'import de l'enviament." }}</p>
      </template>

      <p v-else-if="estat === 'error'" role="alert">
        {{ errorGeneral }}
      </p>

      <button
        type="button"
        class="payment-result__button"
        @click="router.push({ name: 'meves-comandes' })"
      >
        Veure les meves comandes
      </button>
      <button
        type="button"
        class="payment-result__button payment-result__button--secondary"
        @click="router.push({ name: 'comanda' })"
        v-if="estat === 'cancellat' || estat === 'fallit'"
      >
        Tornar-ho a provar
      </button>
    </section>
  </LayoutCompte>
</template>

<style scoped>
.payment-result {
  display: flex;
  max-width: 38rem;
  flex-direction: column;
  gap: 0.75rem;
  margin: 1.25rem auto;
  padding: 1.25rem;
  border: 1px solid #e5dac8;
  border-radius: 0.7rem;
  background: #fffdf8;
  text-align: center;
}

.payment-result h2 {
  margin: 0;
  color: #442d2a;
  font-family: Georgia, "Times New Roman", serif;
}

.payment-result p {
  margin: 0;
  color: #4d4541;
}

.payment-result__button {
  min-height: 2.2rem;
  border: 0;
  border-radius: 0.35rem;
  color: #fff;
  background: #a00000;
  cursor: pointer;
  font: inherit;
  font-weight: 700;
}

.payment-result__button--secondary {
  border: 1px solid #d7cbbb;
  color: #4d4541;
  background: #fff;
}
</style>

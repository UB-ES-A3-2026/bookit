<script setup>
import axios from "axios";
import { reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import bibliotecaImage from "../assets/biblioteca.jpg";

const route = useRoute();
const router = useRouter();
const apiUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

const formulari = reactive({
  contrasenya: "",
  confirmarContrasenya: "",
});
const errors = reactive({
  contrasenya: "",
  confirmarContrasenya: "",
});
const errorGeneral = ref("");
const enviant = ref(false);
const correcte = ref(false);
const missatgeCorrecte = ref("");

function netejaError(camp) {
  errors[camp] = "";
  errorGeneral.value = "";
}

function validaFormulari() {
  errors.contrasenya = formulari.contrasenya
    ? ""
    : "Aquest camp és obligatori.";

  if (!formulari.confirmarContrasenya) {
    errors.confirmarContrasenya = "Aquest camp és obligatori.";
  } else if (formulari.confirmarContrasenya !== formulari.contrasenya) {
    errors.confirmarContrasenya = "Les contrasenyes no coincideixen.";
  } else {
    errors.confirmarContrasenya = "";
  }

  return !errors.contrasenya && !errors.confirmarContrasenya;
}

function urlRestabliment() {
  const { uidb64, token } = route.params;
  return `${apiUrl}/api/auth/contrasenya/restablir/${encodeURIComponent(uidb64)}/${encodeURIComponent(token)}/`;
}

async function restablirContrasenya() {
  netejaError("contrasenya");
  netejaError("confirmarContrasenya");

  if (!route.params.uidb64 || !route.params.token) {
    errorGeneral.value =
      "L'enllaç per canviar la contrasenya no és vàlid o ha caducat.";
    return;
  }
  if (!validaFormulari()) {
    return;
  }

  enviant.value = true;
  try {
    const resposta = await axios.post(urlRestabliment(), {
      contrasenya: formulari.contrasenya,
    });
    correcte.value = true;
    missatgeCorrecte.value =
      resposta.data?.detail ?? "La contrasenya s'ha canviat correctament.";
  } catch (error) {
    const missatgesContrasenya = error.response?.data?.contrasenya;
    if (error.response?.status === 400 && Array.isArray(missatgesContrasenya)) {
      errors.contrasenya = missatgesContrasenya.join(" ");
    } else if (error.response?.status === 400 && error.response.data?.detail) {
      errorGeneral.value = error.response.data.detail;
    } else {
      errorGeneral.value =
        "No s'ha pogut canviar la contrasenya. Torna-ho a provar més tard.";
    }
  } finally {
    enviant.value = false;
  }
}
</script>

<template>
  <main
    class="reset-password-page"
    :style="{ backgroundImage: `url(${bibliotecaImage})` }"
  >
    <div class="reset-password-page__overlay"></div>

    <section
      class="reset-password-modal"
      aria-labelledby="reset-password-title"
    >
      <p class="reset-password-modal__welcome">Recuperació del compte</p>
      <h1 id="reset-password-title">Crear una contrasenya nova</h1>

      <div v-if="correcte" class="reset-password-success" role="status">
        <p>{{ missatgeCorrecte }}</p>
        <button
          class="reset-password-modal__button"
          type="button"
          @click="router.push({ name: 'inici-sessio' })"
        >
          Iniciar sessió
        </button>
      </div>

      <form
        v-else
        class="reset-password-form"
        novalidate
        @submit.prevent="restablirContrasenya"
      >
        <div class="reset-password-form__field">
          <label for="nova-contrasenya">Contrasenya nova</label>
          <input
            id="nova-contrasenya"
            v-model="formulari.contrasenya"
            name="contrasenya"
            type="password"
            autocomplete="new-password"
            placeholder="Mínim 8 caràcters"
            :aria-invalid="Boolean(errors.contrasenya)"
            aria-describedby="nova-contrasenya-error"
            @input="netejaError('contrasenya')"
          />
          <p
            id="nova-contrasenya-error"
            class="reset-password-form__error"
            aria-live="polite"
          >
            {{ errors.contrasenya }}
          </p>
        </div>

        <div class="reset-password-form__field">
          <label for="confirmar-nova-contrasenya">Confirmar contrasenya</label>
          <input
            id="confirmar-nova-contrasenya"
            v-model="formulari.confirmarContrasenya"
            name="confirmarContrasenya"
            type="password"
            autocomplete="new-password"
            placeholder="Repeteix la contrasenya"
            :aria-invalid="Boolean(errors.confirmarContrasenya)"
            aria-describedby="confirmar-nova-contrasenya-error"
            @input="netejaError('confirmarContrasenya')"
          />
          <p
            id="confirmar-nova-contrasenya-error"
            class="reset-password-form__error"
            aria-live="polite"
          >
            {{ errors.confirmarContrasenya }}
          </p>
        </div>

        <p
          v-if="errorGeneral"
          class="reset-password-form__general-error"
          role="alert"
        >
          {{ errorGeneral }}
        </p>

        <button
          class="reset-password-modal__button"
          type="submit"
          :disabled="enviant"
          :aria-busy="enviant"
        >
          {{ enviant ? "Canviant..." : "Canviar contrasenya" }}
          <span aria-hidden="true">→</span>
        </button>
      </form>
    </section>
  </main>
</template>

<style scoped>
.reset-password-page {
  position: relative;
  display: flex;
  min-height: 100svh;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  box-sizing: border-box;
  background-position: center;
  background-size: cover;
}

.reset-password-page__overlay {
  position: fixed;
  inset: 0;
  background: rgb(25 26 31 / 58%);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
}

.reset-password-modal {
  position: relative;
  z-index: 1;
  width: min(100%, 380px);
  box-sizing: border-box;
  padding: 1.25rem;
  border-radius: 0.7rem;
  color: #4d4541;
  background: #fffdf8;
  box-shadow: 0 1.2rem 3rem rgb(0 0 0 / 30%);
}

.reset-password-modal__welcome {
  margin: 0 0 0.25rem;
  color: #756d66;
  font-size: 0.58rem;
  font-weight: 700;
}

.reset-password-modal h1 {
  margin: 0 0 0.9rem;
  color: #442d2a;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.35rem;
}

.reset-password-form,
.reset-password-success {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
}

.reset-password-success p {
  margin: 0;
  color: #39704d;
  text-align: center;
}

.reset-password-form__field {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.reset-password-form__field label {
  color: #4d4541;
  font-size: 0.62rem;
  font-weight: 700;
}

.reset-password-form__field input {
  box-sizing: border-box;
  width: 100%;
  min-height: 2.2rem;
  padding: 0.45rem 0.55rem;
  border: 1px solid #e1d8cd;
  border-radius: 0.35rem;
  color: #4d4541;
  background: #fff;
  font: inherit;
  font-size: 0.7rem;
}

.reset-password-form__field input:focus {
  outline: 2px solid #a00000;
  outline-offset: 1px;
}

.reset-password-form__error,
.reset-password-form__general-error {
  margin: 0;
  color: #a00000;
  font-size: 0.55rem;
}

.reset-password-form__general-error {
  text-align: center;
}

.reset-password-modal__button {
  display: flex;
  min-height: 2.2rem;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  margin-top: 0.2rem;
  padding: 0.35rem 1rem;
  border: 0;
  border-radius: 0.35rem;
  color: #fff;
  background: #a00000;
  cursor: pointer;
  font: inherit;
  font-size: 0.7rem;
  font-weight: 700;
}

.reset-password-modal__button:hover:enabled,
.reset-password-modal__button:focus-visible {
  background: #850000;
}

.reset-password-modal__button:disabled {
  cursor: wait;
  opacity: 0.7;
}

.reset-password-modal__button:focus-visible {
  outline: 2px solid #a00000;
  outline-offset: 2px;
}

@media (max-width: 420px) {
  .reset-password-page {
    align-items: flex-start;
    padding: 0.6rem;
  }

  .reset-password-modal {
    padding: 1rem;
  }
}
</style>

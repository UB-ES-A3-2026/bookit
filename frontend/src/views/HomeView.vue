<script setup>
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useSessioStore } from "../stores/sessio.js";
import { llistaLlibresInici } from "../services/cataleg.js";
import MenuUsuari from "../components/MenuUsuari.vue";
import NotificacionsCapcalera from "../components/NotificacionsCapcalera.vue";
import bibliotecaImage from "../assets/biblioteca.jpg";
import logoImage from "../assets/bookit-logo.jpg";

const router = useRouter();
const sessio = useSessioStore();

const textCerca = ref("");
const campCerca = ref(null);

// Porta a la pàgina de resultats amb el text cercat a l'adreça (/cerca?q=...).
// Si el camp és buit, no es cerca res i el cursor torna al camp.
function cercaLlibres() {
  const text = textCerca.value.trim();
  if (text === "") {
    campCerca.value.focus();
    return;
  }
  router.push({ name: "cerca", query: { q: text } });
}

// Catàleg de la pantalla d'inici (US22): es carrega pàgina a pàgina a mesura
// que la llista es desplaça cap a la dreta.
const llibres = ref([]);
const paginaCataleg = ref(0);
const hiHaMesLlibres = ref(true);
const carregantCataleg = ref(false);
const errorCataleg = ref("");

// Quan falten menys d'aquests píxels per arribar al final, es demana la pàgina següent.
const MARGE_CARREGA = 200;

async function carregaLlibres() {
  if (carregantCataleg.value || !hiHaMesLlibres.value) {
    return;
  }

  carregantCataleg.value = true;
  errorCataleg.value = "";
  try {
    const dades = await llistaLlibresInici(paginaCataleg.value + 1);
    llibres.value.push(...dades.results);
    paginaCataleg.value += 1;
    hiHaMesLlibres.value = Boolean(dades.next);
  } catch {
    errorCataleg.value =
      "No s'ha pogut carregar el catàleg. Torna-ho a provar més tard.";
  } finally {
    carregantCataleg.value = false;
  }
}

function enDesplacarCataleg(event) {
  const llista = event.target;
  const restant = llista.scrollWidth - llista.scrollLeft - llista.clientWidth;
  if (restant <= MARGE_CARREGA) {
    carregaLlibres();
  }
}

function rutaDetall(llibre) {
  return {
    name: "detall-llibre",
    params: { id: llibre.id },
    query: {
      titol: llibre.titol,
      autor: llibre.autor,
      portada: llibre.portada || "",
    },
  };
}

onMounted(carregaLlibres);
</script>

<template>
  <main class="home-page">
    <a class="skip-link" href="#contingut-principal">Vés al contingut principal</a>
    <header class="site-header">
      <RouterLink class="brand" to="/" aria-label="bookit inici">
        <span
          class="brand-mark"
          :style="{ backgroundImage: `url(${logoImage})` }"
          aria-hidden="true"
        ></span>
        <span>bookit.</span>
      </RouterLink>

      <p class="header-quote">
        “La lectura és per a la ment el que l'exercici és per al cos.” — Joseph
        Addison
      </p>

      <nav class="header-actions" aria-label="Compte">
        <template v-if="sessio.autenticat">
          <NotificacionsCapcalera />
          <MenuUsuari />
          <button class="logout-button" type="button" @click="sessio.tancarSessio">
            Tancar sessió
          </button>
        </template>
        <template v-else>
          <RouterLink class="login-link" to="/inicia-sessio">
            Inicia sessió
          </RouterLink>
          <RouterLink class="register-button" to="/registre">
            Registra't
          </RouterLink>
        </template>
      </nav>
    </header>

    <section id="contingut-principal" class="hero-section">
      <img
        class="hero-image"
        :src="bibliotecaImage"
        alt="Interior lluminós d'una biblioteca amb prestatgeries de llibres"
      />
      <div class="hero-content">
        <p class="eyebrow">La literatura, a la porta de casa</p>
        <h1>Històries que arriben<br />fins a tu.</h1>
        <p class="hero-description">
          Descobreix els llibres de les biblioteques de la teva ciutat i rep-los
          a casa de manera fàcil, ràpida i sostenible.
        </p>

        <form class="search-box" role="search" @submit.prevent="cercaLlibres">
          <label class="search-box__label" for="cerca-llibres">
            Cerca llibres per títol, autor o ISBN
          </label>
          <svg
            class="search-box__icon"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <circle cx="11" cy="11" r="7" />
            <line x1="16.5" y1="16.5" x2="21" y2="21" />
          </svg>
          <input
            id="cerca-llibres"
            ref="campCerca"
            v-model="textCerca"
            type="search"
            name="q"
            autocomplete="off"
            placeholder="Quin llibre busques?"
          />
          <button type="submit">
            Buscar llibres
            <span aria-hidden="true">→</span>
          </button>
        </form>
      </div>
    </section>

    <section class="cataleg-inici" aria-labelledby="titol-cataleg-inici">
      <div class="cataleg-inici__capcalera">
        <p class="eyebrow">Catàleg</p>
        <h2 id="titol-cataleg-inici">Descobreix llibres</h2>
      </div>

      <ul
        v-if="llibres.length > 0"
        class="cataleg-inici__llista"
        aria-label="Llibres del catàleg"
        tabindex="0"
        @scroll="enDesplacarCataleg"
      >
        <li v-for="llibre in llibres" :key="llibre.id" class="llibre-inici">
          <RouterLink class="llibre-inici__enllac" :to="rutaDetall(llibre)">
            <img
              v-if="llibre.portada"
              class="llibre-inici__portada"
              :src="llibre.portada"
              :alt="`Portada de ${llibre.titol}`"
              loading="lazy"
            />
            <span
              v-else
              class="llibre-inici__portada llibre-inici__portada--buida"
              aria-hidden="true"
            >{{ llibre.titol }}</span>
            <strong class="llibre-inici__titol">{{ llibre.titol }}</strong>
            <span class="llibre-inici__autor">{{ llibre.autor }}</span>
            <span
              class="llibre-inici__disponibilitat"
              :class="{ 'llibre-inici__disponibilitat--no': !llibre.disponible }"
            >
              {{ llibre.disponible ? "Disponible" : "No disponible" }}
            </span>
          </RouterLink>
        </li>
      </ul>

      <p v-if="carregantCataleg" class="cataleg-inici__estat" role="status">
        Carregant llibres...
      </p>
      <div
        v-else-if="errorCataleg"
        class="cataleg-inici__estat cataleg-inici__estat--error"
        role="alert"
      >
        <p>{{ errorCataleg }}</p>
        <button type="button" @click="carregaLlibres">Tornar-ho a provar</button>
      </div>
      <p v-else-if="llibres.length === 0" class="cataleg-inici__estat">
        Encara no hi ha cap llibre al catàleg.
      </p>
    </section>

    <footer class="benefits" aria-label="Avantatges de bookit">
      <article class="benefit">
        <span class="benefit-icon" aria-hidden="true">▣</span>
        <div>
          <strong>Més de 20.000 llibres</strong>
          <span>de la xarxa pública</span>
        </div>
      </article>
      <article class="benefit">
        <span class="benefit-icon" aria-hidden="true">◷</span>
        <div>
          <strong>Lliurament en 24–48 h</strong>
          <span>a la teva adreça</span>
        </div>
      </article>
      <article class="benefit">
        <span class="benefit-icon" aria-hidden="true">⌖</span>
        <div>
          <strong>12 biblioteques</strong>
          <span>connectades a prop teu</span>
        </div>
      </article>
    </footer>
  </main>
</template>

<style scoped>
.home-page {
  min-height: 100svh;
  color: #241914;
  background: #f9f4eb;
}

.skip-link {
  position: absolute;
  z-index: 3;
  top: 0;
  left: 0;
  padding: 0.75rem 1rem;
  color: #fff;
  background: #5f0000;
  transform: translateY(-100%);
}

.skip-link:focus {
  transform: translateY(0);
}

.site-header {
  position: relative;
  /* Per sobre de la portada, perquè s'hi pugui desplegar el panell de notificacions. */
  z-index: 2;
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  column-gap: 1rem;
  align-items: center;
  min-height: 62px;
  padding: 0 max(1.25rem, calc((100% - 1170px) / 2));
  background: #fffdf9;
  box-sizing: border-box;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  justify-self: start;
  color: #271d1a;
  font-size: 1.25rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  text-decoration: none;
}

.brand:focus-visible,
.register-button:focus-visible {
  outline: 3px solid #ffbf47;
  outline-offset: 3px;
}

.brand-mark {
  display: block;
  width: 2rem;
  height: 2rem;
  border-radius: 0.35rem;
  background-position: center 36%;
  background-size: auto 240%;
}

.header-quote {
  max-width: 30rem;
  color: #6b5d52;
  font-family: Georgia, serif;
  font-size: 0.7rem;
  font-weight: 700;
  text-align: center;
}

.header-actions {
  display: flex;
  align-items: center;
  justify-self: end;
  gap: 1.1rem;
}

.login-link {
  color: #241914;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}

.login-link:hover,
.login-link:focus-visible {
  color: #980000;
}

.register-button {
  padding: 0.65rem 1.2rem;
  white-space: nowrap;
  border-radius: 0.55rem;
  color: #fff;
  background: #980000;
  box-shadow: 0 0.2rem 0.35rem rgb(72 0 0 / 20%);
  font-weight: 700;
  text-decoration: none;
  transition:
    background-color 0.2s ease,
    transform 0.2s ease;
}

.register-button:hover,
.register-button:focus-visible {
  background: #720000;
  transform: translateY(-1px);
}

.hero-section {
  position: relative;
  display: grid;
  overflow: hidden;
  min-height: 618px;
  place-items: start center;
  padding: 4rem 1.5rem 3rem;
  box-sizing: border-box;
}

.hero-image {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center;
}

.hero-section > *:not(.hero-image) {
  position: relative;
  z-index: 1;
}

.hero-section::before {
  position: absolute;
  inset: 0;
  content: "";
  background: linear-gradient(
    to bottom,
    rgb(255 253 249 / 88%) 0%,
    rgb(255 253 249 / 42%) 16%,
    rgb(255 253 249 / 18%) 34%,
    rgb(255 253 249 / 18%) 66%,
    rgb(255 253 249 / 42%) 84%,
    rgb(255 253 249 / 90%) 100%
  );
}

.hero-content {
  max-width: 52rem;
  text-align: center;
  text-shadow: 0 0 1.5rem rgb(255 253 249 / 92%);
}

.eyebrow {
  margin: 0 0 1rem;
  color: #7d1713;
  font-size: 0.75rem;
  font-weight: 800;
  letter-spacing: 0.2em;
  text-transform: uppercase;
}

.eyebrow::before {
  display: inline-block;
  width: 1.25rem;
  margin: 0 0.7rem 0.2rem 0;
  border-top: 1px solid currentColor;
  content: "";
}

.hero-content h1 {
  margin: 0;
  color: #241914;
  font-family: Georgia, "Times New Roman", serif;
  font-size: clamp(2.8rem, 4vw, 3.25rem);
  font-weight: 700;
  letter-spacing: -0.04em;
  line-height: 1;
  text-shadow:
    0 0 0.2rem rgb(255 253 249 / 100%),
    0 0 1.25rem rgb(255 253 249 / 95%);
}

.hero-description {
  max-width: 40rem;
  margin: 1rem auto 0;
  padding: 0;
  border-radius: 0;
  color: #211612;
  background: transparent;
  font-size: 0.9rem;
  font-weight: 600;
  line-height: 1.35;
  text-shadow: 0 0 0.9rem rgb(255 253 249 / 100%);
}

.search-box {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  max-width: 46rem;
  margin: 2.5rem auto 0;
  padding: 0.45rem 0.45rem 0.45rem 1.25rem;
  border-radius: 0.6rem;
  background: #fffdf8;
  box-shadow: 0 0.8rem 2rem rgb(36 25 20 / 22%);
  text-shadow: none;
}

/* L'etiqueta no es veu, però els lectors de pantalla la llegeixen. */
.search-box__label {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.search-box__icon {
  width: 1.25rem;
  height: 1.25rem;
  flex: 0 0 1.25rem;
  fill: none;
  stroke: #8e8176;
  stroke-linecap: round;
  stroke-width: 2;
}

.search-box input {
  min-width: 0;
  flex: 1;
  padding: 0.6rem 0;
  border: 0;
  color: #241914;
  background: transparent;
  font: inherit;
  font-size: 0.95rem;
}

.search-box input::placeholder {
  color: #aea7a0;
}

.search-box input:focus {
  outline: none;
}

.search-box:focus-within {
  outline: 2px solid #a00000;
  outline-offset: 2px;
}

.search-box button {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.8rem 1.4rem;
  border: 0;
  border-radius: 0.45rem;
  color: #fff;
  background: #980000;
  box-shadow: 0 0.2rem 0.35rem rgb(72 0 0 / 20%);
  cursor: pointer;
  font: inherit;
  font-weight: 700;
  white-space: nowrap;
}

.search-box button:hover,
.search-box button:focus-visible {
  background: #720000;
}

.benefits {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  min-height: 88px;
  align-items: center;
  padding: 0 max(1.25rem, calc((100% - 1000px) / 2));
  background: #f5ecdc;
  box-sizing: border-box;
}

.benefit {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.8rem;
  padding: 0.35rem 1.5rem;
  color: #40342d;
}

.benefit + .benefit {
  border-left: 1px solid #dfd1bd;
}

.benefit-icon {
  display: grid;
  width: 2.2rem;
  height: 2.2rem;
  flex: 0 0 2.2rem;
  place-items: center;
  border-radius: 0.55rem;
  color: #a00000;
  background: #fff6e5;
  font-size: 1.25rem;
}

.benefit div {
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}

.benefit strong {
  font-size: 0.85rem;
}

.benefit div span {
  color: #6b5d52;
  font-size: 0.75rem;
}

.cataleg-inici {
  padding: 2.5rem max(1.25rem, calc((100% - 1170px) / 2)) 2rem;
}

.cataleg-inici__capcalera h2 {
  margin: 0 0 1.25rem;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 1.8rem;
  letter-spacing: -0.03em;
}

.cataleg-inici__capcalera .eyebrow {
  margin-bottom: 0.4rem;
}

/* Una sola fila que es desplaça en horitzontal; cada llibre s'hi encaixa. */
.cataleg-inici__llista {
  display: flex;
  gap: 1.25rem;
  margin: 0;
  padding: 0.25rem 0.25rem 1rem;
  overflow-x: auto;
  list-style: none;
  scroll-snap-type: x proximity;
}

.cataleg-inici__llista:focus-visible {
  outline: 2px solid #a00000;
  outline-offset: 2px;
}

.llibre-inici {
  flex: 0 0 10rem;
  scroll-snap-align: start;
}

.llibre-inici__enllac {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  height: 100%;
  color: inherit;
  text-decoration: none;
}

.llibre-inici__enllac:focus-visible {
  outline: 3px solid #ffbf47;
  outline-offset: 3px;
}

.llibre-inici__portada {
  width: 100%;
  aspect-ratio: 2 / 3;
  margin-bottom: 0.35rem;
  border-radius: 0.4rem;
  background: #eadcc6;
  box-shadow: 0 0.4rem 0.9rem rgb(36 25 20 / 16%);
  object-fit: cover;
  transition: transform 0.2s ease;
}

.llibre-inici__enllac:hover .llibre-inici__portada {
  transform: translateY(-3px);
}

.llibre-inici__portada--buida {
  display: grid;
  place-items: center;
  padding: 1rem;
  box-sizing: border-box;
  color: #5f0000;
  font-family: Georgia, serif;
  font-weight: 700;
  text-align: center;
}

.llibre-inici__titol {
  font-size: 0.9rem;
  line-height: 1.25;
}

.llibre-inici__autor {
  color: #6b5d52;
  font-size: 0.8rem;
}

.llibre-inici__disponibilitat {
  color: #2f6b2f;
  font-size: 0.75rem;
  font-weight: 700;
}

.llibre-inici__disponibilitat--no {
  color: #8e8176;
}

.cataleg-inici__estat {
  color: #6b5d52;
}

.cataleg-inici__estat--error {
  color: #7d1713;
}

.cataleg-inici__estat button {
  padding: 0.55rem 1rem;
  border: 1px solid #980000;
  border-radius: 0.45rem;
  color: #980000;
  background: transparent;
  cursor: pointer;
  font: inherit;
  font-weight: 700;
}

/* Amb la sessió iniciada, la cita no hi cap fins que la pantalla és ampla. */
@media (min-width: 701px) and (max-width: 1100px) {

}

@media (max-width: 700px) {
  .site-header {
    grid-template-columns: 1fr auto;
    gap: 0.75rem;
    padding: 0.75rem 1rem;
  }

  .header-quote {
    display: none;
  }

  .header-actions {
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 0.75rem;
    font-size: 0.85rem;
  }

  .hero-section {
    min-height: 31rem;
    padding: 3.5rem 1.25rem 2rem;
  }

  .hero-image {
    object-position: 58% center;
  }

  .hero-content h1 {
    font-size: clamp(2.5rem, 12vw, 3.7rem);
  }

  .hero-description {
    font-size: 0.9rem;
  }

  /* En mòbil, el botó passa a sota del camp i ocupa tot l'ample. */
  .search-box {
    flex-wrap: wrap;
    margin-top: 2rem;
    padding: 0.45rem;
  }

  .search-box__icon {
    margin-left: 0.6rem;
  }

  .search-box button {
    flex: 1 0 100%;
    justify-content: center;
  }

  .benefits {
    grid-template-columns: 1fr;
    gap: 0.75rem;
    padding: 1rem;
  }

  .benefit {
    justify-content: flex-start;
    padding: 0.35rem 0;
  }

  .benefit + .benefit {
    border-top: 1px solid #dfd1bd;
    border-left: 0;
    padding-top: 1rem;
  }
}
</style>

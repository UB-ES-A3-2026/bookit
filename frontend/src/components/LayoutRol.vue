<script setup>
import CapcaleraApp from "./CapcaleraApp.vue";

// Pàgina senzilla per a les biblioteques i els repartidors, que no tenen la barra
// lateral del compte d'usuari. Té les mateixes propietats que LayoutCompte perquè
// una vista pugui fer servir l'una o l'altra segons el rol.
const props = defineProps({
  titol: { type: String, required: true },
  apartat: { type: String, required: true },
  descripcio: { type: String, default: "" },
});
</script>

<template>
  <div class="rol-pagina">
    <CapcaleraApp />

    <main id="contingut-principal" class="rol-contingut">
      <p class="eyebrow">{{ props.apartat }}</p>
      <h1>{{ props.titol }}</h1>
      <p v-if="props.descripcio" class="description">{{ props.descripcio }}</p>

      <slot />
    </main>
  </div>
</template>

<style scoped>
.rol-pagina {
  min-height: 100svh;
  color: #241914;
  background: #f8f3ea;
}

.rol-contingut {
  max-width: 48rem;
  margin: 0 auto;
  padding: 2rem 1.25rem 3rem;
}

.eyebrow {
  margin: 0 0 0.35rem;
  color: #980000;
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

h1 {
  margin: 0;
  font-family: Georgia, "Times New Roman", serif;
  font-size: 2rem;
}

.description {
  margin: 0.5rem 0 1.5rem;
  color: #5d514b;
}
</style>

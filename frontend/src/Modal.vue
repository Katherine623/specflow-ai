<script setup lang="ts">
import { ref, onMounted } from "vue";
import { X } from "lucide-vue-next";
defineProps<{ title: string }>();
defineEmits(["close"]);
const el = ref<HTMLDialogElement>();
onMounted(() => el.value?.showModal());
</script>
<template>
  <dialog ref="el" @cancel.prevent="$emit('close')">
    <header class="row between">
      <h2>{{ title }}</h2>
      <button aria-label="Close" class="ghost" @click="$emit('close')">
        <X />
      </button>
    </header>
    <slot />
  </dialog>
</template>

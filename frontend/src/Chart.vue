<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from "vue";
import * as echarts from "echarts/core";
import { LineChart, PieChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
echarts.use([
  LineChart,
  PieChart,
  GridComponent,
  TooltipComponent,
  SVGRenderer,
]);
const props = defineProps<{ option: echarts.EChartsCoreOption }>();
const root = ref<HTMLElement>();
let chart: echarts.ECharts, observer: ResizeObserver;
onMounted(() => {
  chart = echarts.init(root.value!, undefined, { renderer: "svg" });
  chart.setOption(props.option);
  observer = new ResizeObserver(() => chart.resize());
  observer.observe(root.value!);
});
watch(
  () => props.option,
  (x) => chart?.setOption(x, true),
);
onUnmounted(() => {
  observer?.disconnect();
  chart?.dispose();
});
</script>
<template><div ref="root" class="chart"></div></template>

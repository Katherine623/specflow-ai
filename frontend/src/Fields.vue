<script setup lang="ts">
import { Paperclip } from "lucide-vue-next";
import { useStore, type Input } from "./store";
const s = useStore(),
  { t } = s,
  form = defineModel<Input>({ required: true });
</script>
<template>
  <div class="formgrid">
    <label
      >{{ t("客戶名稱", "Customer name") }} *<input
        v-model="form.customer"
        name="customer"
        required
        maxlength="200"
        :placeholder="t('輸入客戶名稱', 'Enter customer name')"
    /></label>
    <label
      >{{ t("專案名稱", "Project name") }} *<input
        v-model="form.project"
        name="project"
        required
        maxlength="200"
        :placeholder="t('輸入專案名稱', 'Enter project name')"
    /></label>
    <label class="wide"
      >{{ t("需求標題", "Request title") }} *<input
        v-model="form.title"
        name="title"
        required
        maxlength="200"
        :placeholder="t('用一句話描述需求', 'A short, descriptive title')"
    /></label>
    <label
      >{{ t("需求來源", "Request source")
      }}<select v-model="form.source">
        <option
          v-for="x in [
            'Email',
            'Meeting',
            'Customer Feedback',
            'Internal Request',
            'Support Ticket',
          ]"
          :key="x"
          :value="x"
        >
          {{ s.tr(x) }}
        </option>
      </select></label
    >
    <label
      >{{ t("期望交付日", "Requested delivery date")
      }}<input v-model="form.delivery" type="date"
    /></label>
    <label class="wide"
      ><div class="row between">
        {{ t("原始需求", "Original request") }} *<small
          >{{ form.original.length }} / 30,000</small
        >
      </div>
      <textarea
        v-model="form.original"
        name="original"
        required
        maxlength="30000"
        rows="9"
        :placeholder="
          t(
            '貼上客戶 Email、會議紀錄或問題描述…',
            'Paste an email, meeting notes or customer feedback…',
          )
        "
      />
    </label>
    <div class="wide muted row">
      <Paperclip />{{ t("附件 · 後續版本開放", "Attachments · Planned") }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { useStore, type Input } from "./store";
defineProps<{ compact?: boolean; projects?: string[] }>();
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
        list="work-projects"
        required
        maxlength="200"
        :placeholder="t('輸入專案名稱', 'Enter project name')"
    /></label>
    <datalist id="work-projects">
      <option v-for="name of projects" :key="name" :value="name" />
    </datalist>
    <label class="wide"
      ><div class="row between">
        {{ t("需求內容", "Request details") }} *<small
          >{{ form.original.length }} / 30,000</small
        >
      </div>
      <textarea
        v-model="form.original"
        name="original"
        required
        maxlength="30000"
        rows="7"
        :placeholder="
          form.source === 'Email'
            ? t(
                '貼上客戶的郵件內容與主旨…',
                'Paste the email subject and message…',
              )
            : t(
                '描述客戶的需求、遇到的問題與預期結果…',
                'Paste an email, meeting notes specifications or customer feedback…',
              )
        "
      />
    </label>
    <label
      >{{ t("預計交付日期（選填）", "Target delivery (optional)")
      }}<input name="delivery" v-model="form.delivery" type="date"
    /></label>
    <details class="wide extraFields" :open="!compact">
      <summary>
        {{ t("其他資訊", "More details")
        }}<span v-if="form.title"> · {{ form.title }}</span>
      </summary>
      <label class="wide"
        >{{ t("需求標題", "Request title") }} *<input
          v-model="form.title"
          name="title"
          :required="!compact"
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
    </details>
  </div>
</template>

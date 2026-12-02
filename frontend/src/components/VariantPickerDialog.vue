<script setup lang="ts">
  /**
   * Výber setu, keď je pod číslom z krabice viac setov (4206-1 koľajnice,
   * 4206-2 smetiarske auto). Stav drží `useVariantPicker` u rodiča; dialóg
   * len ukáže zoznam s fotkou, názvom, rokom a témou a vráti voľbu.
   */
  import type { SetVariant } from '@/api/types'
  import { useI18n } from 'vue-i18n'
  import SetImage from '@/components/SetImage.vue'
  import { imageSrc } from '@/utils/imageSrc'

  defineProps<{ open: boolean, variants: SetVariant[], number: string }>()
  const emit = defineEmits<{ choose: [num: string | null] }>()

  const { t } = useI18n()
</script>

<template>
  <v-dialog max-width="520" :model-value="open" @update:model-value="value => { if (!value) emit('choose', null) }">
    <v-card :title="t('variants.title', { num: number })">
      <v-card-text class="pt-0">
        <div class="text-body-medium text-medium-emphasis mb-3">{{ t('variants.hint') }}</div>

        <v-list class="pa-0" lines="two">
          <v-list-item
            v-for="variant in variants"
            :key="variant.catalog_num"
            class="px-2 rounded-lg"
            :data-test="`variant-${variant.catalog_num}`"
            @click="emit('choose', variant.catalog_num)"
          >
            <template #prepend>
              <SetImage
                :alt="variant.name"
                class="me-3"
                rounded="md"
                :size="56"
                :src="imageSrc(variant.image_url) ?? undefined"
                style="width: 72px"
              />
            </template>

            <v-list-item-title class="text-body-large font-weight-medium">{{ variant.name }}</v-list-item-title>

            <v-list-item-subtitle>
              {{ [variant.catalog_num, variant.year, variant.theme].filter(Boolean).join(' · ') }}
            </v-list-item-subtitle>
          </v-list-item>
        </v-list>
      </v-card-text>

      <v-card-actions>
        <v-spacer />
        <v-btn variant="text" @click="emit('choose', null)">{{ t('add.cancel') }}</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

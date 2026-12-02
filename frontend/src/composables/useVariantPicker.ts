/**
 * Číslo z krabice bez variantu môže patriť viacerým setom: 4206-1 sú
 * koľajnice (2007), 4206-2 smetiarske auto (2012). Pridať set aj Overiť cenu
 * sa pred hľadaním opýtajú servera (`GET /catalog/{num}/variants`, jedno
 * hľadanie Rebrickable, zadarmo) a pri viacerých nechajú vybrať v dialógu
 * `VariantPickerDialog`. Číslo s variantom, čiarový kód aj sériu (71046) to
 * nechá tak.
 */

import type { SetVariant } from '@/api/types'
import type { Ref } from 'vue'
import { ref } from 'vue'
import { api } from '@/api/client'

export function useVariantPicker (): {
  open: Ref<boolean>
  variants: Ref<SetVariant[]>
  /** Číslo na hľadanie: zvolený variant, pôvodné číslo, alebo null pri zrušení. */
  pick: (raw: string) => Promise<string | null>
  choose: (num: string | null) => void
} {
  const open = ref(false)
  const variants = ref<SetVariant[]>([])
  let resolver: ((num: string | null) => void) | null = null

  async function pick (raw: string): Promise<string | null> {
    const value = raw.trim()
    if (!/^\d+$/.test(value)) {
      return value
    }
    const { data } = await api.GET('/catalog/{num}/variants', { params: { path: { num: value } } })
    if (!data || data.length < 2) {
      return value
    }
    variants.value = data
    open.value = true
    return new Promise(resolve => {
      resolver = resolve
    })
  }

  function choose (num: string | null): void {
    open.value = false
    const done = resolver
    resolver = null
    done?.(num)
  }

  return { open, variants, pick, choose }
}

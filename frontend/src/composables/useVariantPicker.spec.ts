import type * as Client from '@/api/client'
import { describe, expect, it, vi } from 'vitest'
import { useVariantPicker } from './useVariantPicker'

let answer: unknown[] = []
const asked: string[] = []

vi.mock('@/api/client', async original => ({
  ...(await original<typeof Client>()),
  api: {
    GET: async (_path: string, options: { params: { path: { num: string } } }) => {
      asked.push(options.params.path.num)
      return { data: answer }
    },
  },
}))

const TRACK = { catalog_num: '4206-1', name: '9V Train Switching Track Collection', year: 2007 }
const TRUCK = { catalog_num: '4206-2', name: 'Recycling Truck', year: 2012 }

describe('výber variantu pri holom čísle', () => {
  it('číslo s variantom ide ďalej bez otázky', async () => {
    asked.length = 0
    const picker = useVariantPicker()
    expect(await picker.pick('4206-2')).toBe('4206-2')
    expect(asked).toEqual([])
  })

  it('jeden variant: ide ďalej s tým, čo používateľ napísal', async () => {
    answer = [TRACK]
    const picker = useVariantPicker()
    expect(await picker.pick('4206')).toBe('4206')
    expect(picker.open.value).toBe(false)
  })

  it('viac variantov: otvorí výber a vráti zvolený set', async () => {
    answer = [TRACK, TRUCK]
    const picker = useVariantPicker()
    const chosen = picker.pick(' 4206 ')
    await vi.waitFor(() => expect(picker.open.value).toBe(true))
    expect(picker.variants.value.map(v => v.catalog_num)).toEqual(['4206-1', '4206-2'])

    picker.choose('4206-2')
    expect(await chosen).toBe('4206-2')
    expect(picker.open.value).toBe(false)
  })

  it('zrušený výber vráti null, hľadanie sa nespustí', async () => {
    answer = [TRACK, TRUCK]
    const picker = useVariantPicker()
    const chosen = picker.pick('4206')
    await vi.waitFor(() => expect(picker.open.value).toBe(true))
    picker.choose(null)
    expect(await chosen).toBeNull()
  })
})

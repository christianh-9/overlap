import { useQuery } from '@tanstack/react-query'
import { api } from './client'
import { unwrap } from './errors'
import type { components } from './schema'

export type CheckIns = components['schemas']['CheckInsOut']
export type FreeNow = components['schemas']['FreeNowOut']

export function useCheckIns() {
  return useQuery({
    queryKey: ['checkins'],
    queryFn: async () => unwrap(await api.GET('/checkins')),
    refetchInterval: 60_000,
  })
}

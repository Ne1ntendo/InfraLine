import { request, toQuery } from './client'

/** All active technicians, by name. Administrators only. */
export async function getTechnicians() {
  const load = (page) => request(`/users${toQuery({ role: 'TECHNICIAN', page, pageSize: 100 })}`)
  const first = await load(1)
  const others = await Promise.all(
    Array.from({ length: first.pageCount - 1 }, (_, index) => load(index + 2)),
  )
  return [first, ...others].flatMap((result) => result.items)
}

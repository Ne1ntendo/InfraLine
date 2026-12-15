import { requestAllItems } from './client'

/** All active technicians, by name. Administrators only. */
export function getTechnicians() {
  return requestAllItems('/users', { role: 'TECHNICIAN' })
}

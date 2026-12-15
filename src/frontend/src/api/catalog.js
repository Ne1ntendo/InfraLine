// Locations and tags (managed by the IT department in Django admin).
import { request, toQuery } from './client'

/** Children of a location, or the campuses when `parentId` is left out. */
export function getLocations(parentId) {
  return request(`/locations${toQuery({ parent: parentId })}`)
}

/** All tags: [{ id, name, description }]. */
export function getTags() {
  return request('/tags')
}

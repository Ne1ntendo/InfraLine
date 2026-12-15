// Locations and tags (managed by the IT department in Django admin).
import { request, toQuery } from './client'

/** Children of a location, or the campuses when `parentId` is left out. */
export function getLocations(parentId) {
  return request(`/locations${toQuery({ parent: parentId })}`)
}

/**
 * Ids from the campus down to a report's location, e.g. [1, 5, 9]. The API only
 * gives the first and last id, so the levels between are found by name. Returns
 * [] when a level is no longer available, so the user has to choose again.
 */
export async function getLocationPath({ id, campusId, block, floor, room }) {
  const path = [campusId]
  for (const name of [block, floor, room].filter(Boolean)) {
    const children = await getLocations(path.at(-1))
    const child = children.find((location) => location.name === name)
    if (!child) return []
    path.push(child.id)
  }
  return path.at(-1) === id ? path : []
}

/** All tags: [{ id, name, description }]. */
export function getTags() {
  return request('/tags')
}

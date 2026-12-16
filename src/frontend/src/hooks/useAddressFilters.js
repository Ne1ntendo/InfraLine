import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

const SEARCH_DEBOUNCE_MS = 300

/**
 * Keeps the filters of a list in the address (/history?resolved=true&page=2), so
 * they survive a refresh and coming back from a detail page.
 * @param {Record<string, string>} defaults  every filter with its default value, which
 *   is left out of the address; needs `search`. Declare it outside the component.
 * @returns {{values: object, setValue: (name: string, value: string) => void,
 *   searchInput: string, setSearchInput: (text: string) => void}}
 *   `searchInput` is the text being typed; `values.search` follows after a short wait.
 */
export function useAddressFilters(defaults) {
  const [params, setParams] = useSearchParams()
  const values = Object.fromEntries(
    Object.entries(defaults).map(([name, value]) => [name, params.get(name) ?? value]),
  )
  const { search } = values

  const setValue = useCallback(
    (name, value) => {
      setParams(
        (current) => {
          const next = new URLSearchParams(current)
          if (value === defaults[name]) next.delete(name)
          else next.set(name, value)
          if (name !== 'page') next.delete('page') // new filters start at page 1
          return next
        },
        { replace: true },
      )
    },
    [defaults, setParams],
  )

  // Wait until the user stops typing before searching.
  const [searchInput, setSearchInput] = useState(search)
  useEffect(() => {
    const text = searchInput.trim()
    if (text === search) return undefined
    const timer = setTimeout(() => setValue('search', text), SEARCH_DEBOUNCE_MS)
    return () => clearTimeout(timer)
  }, [searchInput, search, setValue])

  // The address changed some other way, e.g. the page's link in the menu was clicked.
  const [lastSearch, setLastSearch] = useState(search)
  if (search !== lastSearch) {
    setLastSearch(search)
    if (searchInput.trim() !== search) setSearchInput(search)
  }

  return { values, setValue, searchInput, setSearchInput }
}

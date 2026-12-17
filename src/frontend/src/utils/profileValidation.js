import { countCharacters } from './reportValidation'

const NAME_MAX = 150 // PA3 §4.3.1
// Only catches typing mistakes; the backend checks the address properly.
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** Error messages per field, in the shape the API uses. Empty when all is fine. */
export function validateProfile({ fullName, email }) {
  const errors = {}
  if (!fullName) errors.fullName = ['Please enter your full name.']
  else if (countCharacters(fullName) > NAME_MAX) {
    errors.fullName = [`The name is too long (max ${NAME_MAX} characters).`]
  }
  if (!email) errors.email = ['Please enter your email.']
  else if (!EMAIL_PATTERN.test(email)) {
    errors.email = ['Please enter a valid email, for example name@example.com.']
  }
  return errors
}

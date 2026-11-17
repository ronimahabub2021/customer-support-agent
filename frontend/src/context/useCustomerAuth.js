import { useContext } from 'react'
import CustomerAuthContext from './customer-auth-context'

export default function useCustomerAuth() {
  const context = useContext(CustomerAuthContext)

  if (!context) {
    throw new Error(
      'useCustomerAuth must be used inside a CustomerAuthProvider'
    )
  }

  return context
}

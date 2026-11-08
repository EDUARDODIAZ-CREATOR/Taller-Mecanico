export type ClientDraft = {
  given_names: string
  paternal_surname: string
  maternal_surname: string
  primary_email: string
  alternative_email: string
  primary_phone: string
  alternative_phone: string
  state: string
  municipality: string
  city: string
  neighborhood: string
  street: string
  exterior_number: string
}

export type ClientRegistrationPayload = Omit<ClientDraft, 'alternative_email' | 'alternative_phone'> & {
  alternative_email: string | null
  alternative_phone: string | null
}

/** Factory Method: centraliza el formato que consume la API. */
export class ClientRegistrationFactory {
  static empty(): ClientDraft {
    return {
      given_names: '', paternal_surname: '', maternal_surname: '',
      primary_email: '', alternative_email: '', primary_phone: '', alternative_phone: '',
      state: '', municipality: '', city: '', neighborhood: '', street: '', exterior_number: '',
    }
  }

  static create(draft: ClientDraft): ClientRegistrationPayload {
    const clean = (value: string) => value.trim().replace(/\s+/g, ' ')
    return {
      given_names: clean(draft.given_names),
      paternal_surname: clean(draft.paternal_surname),
      maternal_surname: clean(draft.maternal_surname),
      primary_email: clean(draft.primary_email).toLowerCase(),
      alternative_email: draft.alternative_email ? clean(draft.alternative_email).toLowerCase() : null,
      primary_phone: draft.primary_phone.replace(/\D/g, ''),
      alternative_phone: draft.alternative_phone ? draft.alternative_phone.replace(/\D/g, '') : null,
      state: clean(draft.state), municipality: clean(draft.municipality), city: clean(draft.city),
      neighborhood: clean(draft.neighborhood), street: clean(draft.street), exterior_number: clean(draft.exterior_number),
    }
  }
}

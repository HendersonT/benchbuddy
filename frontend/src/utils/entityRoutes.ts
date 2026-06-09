// Maps wiki entity types to frontend detail-page URLs.
// Keep in sync with backend KNOWN_ENTITY_TYPES (src/domain/wiki/entities.py).

const ROUTE_BY_TYPE: Record<string, (id: string) => string> = {
  plasmid: (id) => `/plasmids/${id}`,
  part: (id) => `/inventory/${id}`,
  protocol: (id) => `/protocols/${id}`,
  project: (id) => `/projects/${id}`,
  experiment: (id) => `/experiments/${id}`,
  journal: (id) => `/journal/${id}`,
  person: (id) => `/settings/users#${id}`,
  equipment: (id) => `/equipment/${id}`,
  supplier: (id) => `/suppliers#${id}`,
  primer: (id) => `/primers/${id}`,
  location: (id) => `/locations#${id}`,
  reference: (id) => `/references/${id}`,
  file: (id) => `/files/${id}`,
  collection: (id) => `/collections/${id}`,
  order: (id) => `/orders/${id}`,
  purchase_order: (id) => `/purchase-orders#${id}`,
  chore: (id) => `/chores#${id}`,
  checklist: (id) => `/onboarding/${id}`,
  calendar_event: (id) => `/calendar?event=${id}`,
  task: (id) => `/tasks/${id}`,
};

export function urlForEntity(type: string, id: string): string | null {
  const fn = ROUTE_BY_TYPE[type];
  return fn ? fn(id) : null;
}

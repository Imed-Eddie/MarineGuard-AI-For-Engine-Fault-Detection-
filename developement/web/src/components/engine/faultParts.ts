export type EnginePartId = 'air-filter' | 'air-cooler' | 'injectors';

export const ENGINE_PARTS: Record<EnginePartId, { label: string; description: string }> = {
  'air-filter': {
    label: 'Air filter housing',
    description: 'Intake air filter. Clogging restricts airflow to the engine.',
  },
  'air-cooler': {
    label: 'Air cooler',
    description: 'Charge-air cooler. Fouling reduces its heat transfer.',
  },
  injectors: {
    label: 'Fuel injectors',
    description: 'Injector nozzles. Nozzle faults change the fuel spray pattern.',
  },
};

// Fault types returned by the Stage 2 classifier, mapped to the schematic part they point to.
const FAULT_TO_PART: Record<string, EnginePartId> = {
  AF_Clogging: 'air-filter',
  AC_Fouling: 'air-cooler',
  Injector_Nozzle: 'injectors',
};

export function partForFault(faultType: string | null | undefined): EnginePartId | null {
  if (!faultType) return null;
  return FAULT_TO_PART[faultType] ?? null;
}

// Rows stored before the wording change keep the old label; show the current wording for them.
const LEGACY_UNKNOWN_FAULT = 'Unknown / Unsupported abnormal condition';
const UNKNOWN_FAULT = 'No specific fault type identified';
const FAULT_LABELS: Record<string, string> = {
  AC_Fouling: 'Air cooler fouling',
  AF_Clogging: 'Air filter clogging',
  Injector_Nozzle: 'Injector nozzle fault',
  Pump_Cavitation: 'Cooling-water pump cavitation',
  Turbine_Degradation: 'Turbine degradation',
};

export function displayFaultType(faultType: string): string {
  if (faultType === LEGACY_UNKNOWN_FAULT) return UNKNOWN_FAULT;
  return FAULT_LABELS[faultType] ?? faultType.replace(/_/g, ' ');
}

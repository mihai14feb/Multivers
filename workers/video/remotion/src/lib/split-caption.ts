/** Împarte caption-ul la „·”: prima parte e mesajul, restul e îndemnul. */
export const splitCaption = (text: string): { primary: string; secondary: string } => {
  const [primary = '', ...rest] = text.split(/\s*·\s*/).map((s) => s.trim());
  return { primary, secondary: rest.filter(Boolean).join(' · ') };
};

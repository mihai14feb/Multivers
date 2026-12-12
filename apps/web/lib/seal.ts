/**
 * Semnătura, ca desen: fiecare bară a sigiliului adună octeți din toată semnătura, deci un singur caracter schimbat dă alt sigiliu.
 * E un semn pentru ochi. Verificarea adevărată o face API-ul.
 */
export function sealOf(signature: string, bars = 64): number[] {
  const sums = new Array<number>(bars).fill(0);
  for (let i = 0; i < signature.length; i++) {
    const at = i % bars;
    sums[at] = (sums[at]! * 31 + signature.charCodeAt(i)) % 251;
  }
  return sums.map((v) => v / 250);
}

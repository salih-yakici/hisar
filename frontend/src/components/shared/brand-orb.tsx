import "./brand-orb.css"

/** Kalp gibi atan marka küresi. Dekoratif; yerini ve ölçüsünü içine konduğu ekran verir. */
export function BrandOrb() {
  return (
    <div aria-hidden className="lp-orb">
      <span className="lp-orb-glow-ring" />
      <span className="lp-orb-halo" />
      <span className="lp-orb-halo blur" />
      <span className="lp-orb-dots" />
    </div>
  )
}

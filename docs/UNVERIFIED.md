# Unverified values and claims

Anything here must not be presented as verified in the app. The UI shows a warning badge where these are used. Remove an entry only once it has been checked against a primary source; note the source and date when you do.

| # | Item | Where it comes from | Needed for | How to verify |
|---|---|---|---|---|
| U1 | PRBM cantilever with end moment: γ ≈ 0.7346, K_Θ ≈ 1.5164, Θ_max | project brief | `prbm` | Howell (2001) Ch. 5 |
| U2 | Load-angle fits γ(n), K_Θ(n) and Θ_max for fixed–pinned segments | project brief | `prbm` | Howell & Midha (1995), *J. Mech. Des.* |
| U3 | 3R PRBM parameters | project brief | `prbm` | Su (2009); Chen, Xiong & Huang (2011) |
| U4 | Notch-hinge closed-form compliances and validity ranges of t/R | project brief | `flexures` | Paros & Weisbord (1965); Lobontiu (2002/2003; edition year to confirm) |
| U5 | Hopkins' freedom/constraint space library (the "26 pairs") and FACT test cases | project brief | `fact` | Hopkins (2007) thesis; Hopkins & Culpepper (2010) |
| U6 | S-shaped hinge, bridge-lever amplification ≈ 4.5/5.5 (MCM) and ≈ 4.4/5.3 (FEA), "MCM less stiff than FEA", ~5 % frequency gap | project brief, citing Abedi et al. (2023) | `flexures`, benchmarks | Abedi et al. (2023), not available |
| U7 | Al 7075-T6 σ_y ≈ 503 MPa | project brief, citing Abedi et al. (2023) | `materials.json` | Abedi (2023) or a supplier datasheet |
| U8 | 10-bar truss density and ±2 in displacement limit | classic problem, not stated in Hull et al. (2007) | M7 benchmark | Venkayya (1971); Haug & Arora (1979) |
| U9 | Acer & Şabanoviç venue = IEEE ICIT 2013 | file name only | citation | IEEE Xplore entry |
| U10 | Xiong et al. published version (journal, year) | preprint only | citation | publisher site |
| U11 | Yeoh coefficients for the Thuruthel elastomer | not published (ANSYS sample material) | `materials.json` | not recoverable; use measured data |
| U12 | Valid strain range of the NinjaFlex Mooney–Rivlin coefficients (Dragone Table 3, after Tawk et al.) | not stated | `fea.hyperelastic` | Tawk et al. (original fit) |
| U13 | Howell (2001) Ch. 1 classification and advantages/challenges wording | R3 missing; Yılmaz §2.1 used as a stand-in | warnings text | Howell (2001) Ch. 1 |

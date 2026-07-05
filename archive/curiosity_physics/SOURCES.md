# Sources — UHECR / LIV / UWB Precursor Research

## Core Precursor Theory (Sommerfeld-Brillouin)

1. **Jakobsen & Mansuripur (2019)** — *On the Nature of the Sommerfeld-Brillouin Forerunners*  
   arXiv:1911.03590 | Quantum Studies: Mathematics and Foundations  
   → Saddle-point asymptotics for Lorentz-model dielectric; precursor chirp rates; front velocity = c

2. **Sommerfeld (1914)** — *Über die Fortpflanzung des Lichtes in dispersierenden Medien*  
   Ann. Phys. 349, 177  
   → Original precursor theory

3. **Brillouin (1960)** — *Wave Propagation and Group Velocity*  
   Academic Press  
   → Classic treatment, two forerunners

4. **Jackson (1975/1999)** — *Classical Electrodynamics*, 2nd/3rd ed., §7.5  
   → Precursor frequencies ~10²⁰ Hz independent of incident light

5. **Oughstun & Sherman (1994)** — *Electromagnetic Pulse Propagation in Causal Dielectrics*  
   Springer  
   → Time-domain precursor analysis

6. **PMC4309966** — *Observation of wave packet distortion during negative-group-velocity transmission*  
   → Experimental negative v_g, Sommerfeld forerunner remains luminal

7. **PMID:11089135** — *Time-domain detection of superluminal group velocity for single microwave pulses*  
   → 440 ps advance in photonic crystal; forerunner at c

8. **PMID:16906992** — *Joint time-frequency and FDTD analysis of precursor fields*  
   → Precursor fields never exceed c

9. **PMID:26480173** — *Optimal pulse penetration using Sommerfeld and Brillouin precursors*  
   → Precursors for remote sensing/medical imaging

10. **arXiv:1203.4461** — *Simple asymptotic forms for Sommerfeld and Brillouin precursors*  
    → Analytical expressions, rise-time effects

11. **arXiv:1302.2586** — *From Sommerfeld and Brillouin forerunners to optical precursors*  
    → Weak susceptibility, narrow resonance limit

12. **PMID:12935083** — *Observation of Sommerfeld precursors on a fluid surface*  
    → Mercury surface waves, capillary transition

## LIV in UHECR Propagation & Air Showers

13. **arXiv:2110.09900** — *Predictions of UHECR Propagation in HMSR*  
    → Modified SimProp; HMSR framework; modified Mandelstam s, inelasticity K(s); f_p < 6×10⁻²³

14. **arXiv:2303.05849** — *New bound on Lorentz violation from absence of vacuum Cherenkov radiation*  
    → CONEX modification; X_max shift ~15 g/cm² at 3 EeV for κ=10⁻²⁰; mass thresholds

15. **arXiv:1710.02507** — *Improved bound on isotropic Lorentz violation from extensive air showers*  
    → Photon sector; TeV gamma rays → air shower bounds

16. **arXiv:0811.2230** — *LIV and Observed Spectrum of UHECRs*  
    → GZK cutoff suppression; HiRes/Auger constraints

17. **arXiv:0906.1735** — *Searching for New Physics with UHECRs*  
    → Planck-scale structure probes; LIV signatures

18. **arXiv:2509.14753** — *LIV in extragalactic propagation of UHE photons and atmospheric showers*  
    → Breit-Wheeler & Bethe-Heitler with LIV

19. **arXiv:1710.00750** — *New test of Lorentz symmetry using UHECRs*  
    → Solar photo-disintegration; spatiotemporal coincident showers

20. **arXiv:hep-ph/0404196** — *Limits on Lorentz Violation from Highest Energy Cosmic Rays*  
    → Partonic content; bounds at 10⁻²¹ level; Λ > 10²¹ GeV

21. **arXiv:2112.06773** — *Testing LIV with Pierre Auger Observatory*  
    → δ_i,n dispersion relations; photon subluminal propagation

22. **arXiv:astro-ph/0412495** — *LIV and Spectrum/Source Power of UHECRs*  
    → GZK effect uncertainty; LIV turning off photomeson

23. **arXiv:0812.0121** — *Testing LIV with UHECR Spectrum*  
    → HiRes/Auger GZK observation; severe LIV constraints

24. **arXiv:2411.04361** — *UHECRs in Light of LIV Effects within Proton Sector*  
    → Proton-sector LIV; photopion threshold elevation

25. **arXiv:2110.09184** — *Quantum gravity phenomenology in UHECR propagation*  
    → Finsler/spacetime foam; GZK opacity horizon modification

26. **arXiv:1708.00266** — *Astroparticle Physics Tests of LIV*  
    → Analytic inelasticity for a+b→c+d with LIV

27. **arXiv:hep-ph/0301191** — *Threshold Effects and Lorentz Symmetry*  
    → Three paradoxes (GZK, TeV-γ, pion stability); dispersion deformations

28. **arXiv:2412.08349** — *Hypothetical LIV and Muon Content of EAS*  
    → Muon puzzle; LIV resolving model discrepancies

29. **arXiv:1701.04865** — *Limits on LIV from UHECR Astrophysics*  
    → Photon sector; γγ→e⁺e⁻ mean free path; GZK photon flux

30. **arXiv:2606.22855** — *Remarks on atmospheric effect of D-foam*  
    → Stringy spacetime foam; subluminal LV for photons

31. **arXiv:astro-ph/0008107** — *Planck-scale deformation of Lorentz symmetry*  
    → LID formalism; UHECR + TeV-γ paradoxes

## Simulation Codes

32. **SimProp** — github.com/SimProp/SimProp  
    LIV in: src/physics/PhotopionProduction.cpp

33. **CONEX** — github.com/conex-air-shower/conex  
    VCh radiation in: src/VChRadiation.cc (per arXiv:2303.05849)

34. **CRPropa3** — github.com/CRPropa/CRPropa3  
    LIV module: src/modules/LIVPropagation.cpp
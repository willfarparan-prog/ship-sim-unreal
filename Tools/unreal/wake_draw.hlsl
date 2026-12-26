// The wake grid for the water to read (M_WakeDraw, Game/ShipWakeField): the
// simulation's state (32-bit, which not every graphics card can filter) copied
// into a half-float texture the water material samples with filtering.
// R surface (m), G foam.
int2 ij = int2(floor(UV * Grid.x));
float3 st = State.Load(int3(ij, 0)).rgb;
return float3(st.r, st.b, 0);

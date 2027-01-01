// The long wake for the water to read (M_WakeScarDraw, Game/ShipWakeField): the
// 32-bit state (Tools/unreal/wake_scar.hlsl) copied into a half-float texture the
// water material samples with filtering. R large bubbles, G fine, B slick.
int2 ij = int2(floor(UV * Grid.x));
return State.Load(int3(ij, 0)).rgb;

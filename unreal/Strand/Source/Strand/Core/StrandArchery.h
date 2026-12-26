// What the player's bow does beyond a plain shot, as plain C++17 with no engine types: the arms that tire on a long draw, the
// arrows that grow stronger while every shot tells, and the few that burn.
//   Sway      begins after two seconds at full draw and is whole after six. It moves the view itself, so the reticle never lies.
//             A shorter draw never sways. The settings scale it, down to nothing.
//   Streak    a hit is worth one point, one in the head two. Three make a True aim, six a Deadly one, which is the most.
//             A miss, a fall or fifteen seconds without a hit end it. An arrow caught on a shield neither adds nor ends.
//   Fire      six arrows wrapped in pitch, one more every twenty seconds. A press lights the next arrow, another puts it out.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace Strand
{
struct FArchery
{
	static constexpr int Most=6, Pitched=6;
	static constexpr float Steady=2.f, Tired=6.f, Patience=15.f, Wrap=20.f;
	static constexpr float Kindled=.4f;      // seconds until a lit arrow burns well enough to be shot as one

	int Points=0, Brands=Pitched, Best=0;
	float Since=0, Wrapping=0, Held=0, Flame=0;
	bool Lit=false;

	int Level() const { return Points>=Most ? 2 : Points>=3 ? 1 : 0; }
	float Might() const { return 1.f+.25f*float(Level()); }
	bool Burning() const { return Lit && Brands>0 && Flame>=1.f; }
	// How far the arms have given out, 0 to 1.
	float Tire() const
	{
		const float T=std::clamp((Held-Steady)/(Tired-Steady),0.f,1.f);
		return T*T*(3.f-2.f*T);
	}

	void Hit(bool Head) { Points=std::min(Most,Points+(Head ? 2 : 1)); Best=std::max(Best,Points); Since=0; }
	void Miss() { Points=0; }
	void Fallen() { Points=0; Held=Flame=OffYaw=OffPitch=0; Lit=false; }
	void Press() { if (Lit) { Lit=false; Flame=0; } else if (Brands>0) Lit=true; }
	// The arrow has left the string. True if it burns.
	bool Loosed()
	{
		const bool Burns=Burning();
		if (Burns) --Brands;
		if (Burns || Brands<=0) { Lit=false; Flame=0; }
		Release();
		return Burns;
	}
	void Release() { Held=OffYaw=OffPitch=0; }
	void Step(float Dt)
	{
		Since+=Dt;
		if (Points && Since>Patience) Points=0;
		if (Brands<Pitched) { Wrapping+=Dt; if (Wrapping>=Wrap) { ++Brands; Wrapping=0; } }
		else Wrapping=0;
		Flame=Lit ? std::min(1.f,Flame+Dt/Kindled) : 0.f;
	}
	// Call while the string is held. Turns the view by what the arms have drifted since the last call, so that the player can
	// lean against it and nothing jumps when he lets go.
	void Hold(bool Full,float Scale,float Dt,float& Yaw,float& Pitch)
	{
		if (!Full) { Release(); return; }
		Held+=Dt;
		const float Grow=Tire()*std::clamp(Scale,0.f,1.f), T=std::max(0.f,Held-Steady);
		const float Side=.0105f*Grow*(std::sin(1.7f*T)+.45f*std::sin(4.1f*T+1.f));
		const float Rise=.0085f*Grow*(std::sin(2.3f*T+2.f)+.4f*std::sin(5.3f*T)-.35f);      // tired arms also sink
		Yaw+=Side-OffYaw; Pitch+=Rise-OffPitch;
		OffYaw=Side; OffPitch=Rise;
	}
private:
	float OffYaw=0, OffPitch=0;
};
}

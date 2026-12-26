#if !UE_BUILD_SHIPPING
// Opt-in visual fixture. Use -SiegeTour=0 -SiegeEffectsCheck at 30 Hz on the normal map.
static bool SiegeEffectsCheck()
{
    static const bool Enabled=FParse::Param(FCommandLine::Get(),TEXT("SiegeEffectsCheck"));
    return Enabled;
}
#endif

// Shared controls. The test driver supplies intentions to the same fighter as the player.
void AStrandBattle::SiegeInput(FHeroInput& In,float Dt)
{
    FSiege& S=*Story;
    if(!Fighter) { if(!bDemo) S.AirInput(*Dragons[0],In,Dt); return; }
    auto& F=*Fighter;
    FSiegeKey Keys;
    if(bDemo)
    {
#if !UE_BUILD_SHIPPING
        if(SiegeEffectsCheck())
        {
            if(TourTicks==60) { S.Broken=true; Sim->Portal[0]=0; }
            if(TourTicks==130) { S.RamWork=1; Sim->Portal[Town::SideGate]=0; }
            if(TourTicks==165) S.District[2]=S.District[4]=1;
            return;
        }
#endif
        const auto P=F.Pos;
        const auto& L=S.Ladders[0];
        const EDeck Deck=S.Feet[Sim->Player].Deck;
        FVec Target=P;
        if(Deck==EDeck::Ladder) In.Forward=1;
        else if(Deck==EDeck::Walk && (!S.Side || S.Stage>=5))
        {
            Target={-27,19,639};
            if(FMath::Abs(P.X+27)<1.55f) Target.Z=663;
        }
        else if(Deck==EDeck::Stair) Target={-27,11,661};
        else if(Deck==EDeck::Ground)
        {
            if(S.Stage==9)
            {
                Target=P.Z>649?S.Lead(P,{0,11,645},{0,11,648}):FVec{0,11,582};
                Keys.Use=P.Z<652;
            }
            else if(P.Z>=640)
            {
                Target=FMath::Abs(P.X)>4 && P.Z<656?FVec{0,11,655}:S.Lead(P,Market,Market);
                Keys.Use=(S.Stage==6 && P.Z>815) || S.Stage==7;
            }
            else if(S.Stage>=6) Target=FMath::Abs(P.X)>2?FVec{0,11,620}:FVec{0,11,657};
            else
            {
                Target={L.X,11,L.Z-.8f};
                Keys.Use=S.Stage>1 && (L.Raise<1 || (TourTicks%3)==0);
            }
        }
        const auto V=Target-P;
        if(V.X*V.X+V.Z*V.Z>.48f)
        {
            In.LookYaw=FMath::UnwindRadians(FMath::Atan2(V.X,V.Z)-F.LookYaw);
            In.Forward=1; In.bRun=true;
        }
        In.bAttack=S.Stage>=4 && S.Stage<9 && FMath::Frac(Clock)<.65f;
    }
    else if(auto* PC=UGameplayStatics::GetPlayerController(this,0))
    {
        Keys.Use=PC->IsInputKeyDown(EKeys::R)||PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Bottom);
        Keys.Cancel=PC->WasInputKeyJustPressed(EKeys::X)||PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Left);
        Keys.Next=PC->WasInputKeyJustPressed(EKeys::Tab)||PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Top);
        Keys.Alt=PC->IsInputKeyDown(EKeys::LeftControl)||(PC->IsInputKeyDown(EKeys::Gamepad_RightShoulder)&&!(Hero().Kind==EHeroKind::Bow&&(In.bGuard||In.bAttack)));      // an archer who aims lights an arrow with it
        Keys.Fire=In.bAttack;
    }
    S.Input(F,In,Keys,Dt);
}
void AStrandBattle::SiegeView(FVec& Want,FVec& Look,float& Fov)
{
    const FSiege& S=*Story;
    if(!bDemo)
    {
        if(!Fighter) return;
        if(S.Mounted) Want.Y+=1.18f;
        if(S.Engine) {Want={50,21.4f,633}; Look=(S.Aim-Want).Unit();Fov=52;return;}
        float T;
        FVec Head=Fighter->Pos+FVec{0,S.Mounted?2.8f:1.64f,0};
        if(!bFirstPerson && S.Block(Head,Want,T)) Want=Head+(Want-Head)*FMath::Max(.05f,T-.08f);
        return;
    }
    bSnap=LastStage!=S.Stage;
    const float Z=S.Ladders[0].Z,A=S.Age;
    auto ShotAt=[&](FVec P,FVec To,float LensAngle=76.f){ Want=P; Look=(To-P).Unit(); Fov=LensAngle; };
#if !UE_BUILD_SHIPPING
    if(SiegeEffectsCheck())
    {
        bSnap=true;
        if(TourTicks<95) ShotAt({3,14,619},{0,13,633},42);
        else if(TourTicks<165) ShotAt({-271,12,841},{RamDoor.X,11,RamDoor.Z},47);
        else if(TourTicks<240) ShotAt({42,23,845},{60,20,860},54);
        else ShotAt({-86,20,852},{-90,17,873},56);
        return;
    }
#endif
    switch(S.Stage)
    {
    case 1: if(S.Side) ShotAt({-42,22,640},{-34,12,601});else ShotAt({-45,16,469+A*.6f},{-38,14,492}); break;
    case 2: ShotAt({-44,HeightAt(-44,Z-8)+4,Z-8},{-37,HeightAt(-37,Z)+2,Z+3});break;
    case 3: ShotAt({-47,19,551+A*.4f},{-33,12,579},67);break;
    case 4: {
        float H=FMath::Clamp(12+(A-5.f)*1.6f,12.f,20.f);
        if(Fighter && !S.Side && A<13) H=Fighter->Pos.Y+1.1f;
        ShotAt({-42.4f,H+.6f,624},{-38,H,630},58);break;
    }break;
    case 5: ShotAt({-25,24,599},{0,18,626});break;
    case 6: ShotAt({-2.1f,14,643+FMath::Clamp((A-16)*3,0.f,18.f)},{1,13,632},73);break;
    case 7: ShotAt({9,17,353},{35,22,410},78);break;
    case 8: ShotAt({-13,17,768+A*.19f},{-20,14,826});break;
    default:
        if(Fighter) {auto P=Fighter->Pos; ShotAt(P+FVec{.8f,3.05f,4},P+FVec{0,1.15f,-5});}
        break;
    }
}
void AStrandBattle::Measure(double Crowd)
{
    const double T=FPlatformTime::Seconds();
    const int N=Story?(Story->Done?10:Story->Stage):1;
    if(LastTime && N==LastStage) {Frames.Add(float(1000*(T-LastTime))); CrowdMs.Add(float(Crowd));}
    LastTime=T;
    if(N!=LastStage || Frames.Num()>=300)
    {
        if(Frames.Num())
        {
            Frames.Sort(); CrowdMs.Sort(); float Sum=0; int Slow=0;
            for(float V:Frames) {Sum+=V; Slow+=V>50;}
            int I=Frames.Num()*95/100;
            UE_LOG(LogTemp,Display,TEXT("WATCH phase=%d n=%d mean=%.2f p95=%.2f max=%.2f over50=%d crowd95=%.2f rssMiB=%llu"),
                    LastStage,Frames.Num(),Sum/Frames.Num(),Frames[I],Frames.Last(),Slow,CrowdMs[I],uint64(FPlatformMemory::GetStats().UsedPhysical>>20));
            Frames.Reset(); CrowdMs.Reset();
        }
        LastStage=N;
    }
    if(!Story) return;
    auto& S=*Story;
    const float A=S.Age;
#if !UE_BUILD_SHIPPING
    if(SiegeEffectsCheck())
    {
        ++TourTicks;
        if(TourTicks==55 || TourTicks==68 || TourTicks==138 || TourTicks==230 || TourTicks==300)
        {
            UE_LOG(LogTemp,Display,TEXT("SiegeEffectsCheck frame=%d boards=%d"),TourTicks,int(Effects.Cardmaker().Timber.size()));
            const FString File=FPaths::ProjectSavedDir()/TEXT("FireReview")/FString::Printf(TEXT("Frame%03d.png"),TourTicks);
            FScreenshotRequest::RequestScreenshot(File,false,false);
        }
        if(TourTicks==310) FPlatformMisc::RequestExit(false);
        return;
    }
#endif
    if(++TourTicks%100==0 || A<.06f || (N==10 && SiegeShot!=10))
    {
        FVec P=Fighter?Fighter->Pos:S.Sky[0].At;
        UE_LOG(LogTemp,Display,TEXT("SIEGE %.1f phase=%d age=%.1f hero=%d pos=%.1f,%.1f,%.1f count=%d deck=%d crest=%d doors=%.2f ram=%.2f saved=%d lost=%d recovered=%d districts=%d routes=%d"),
            Sim->Time,N,A,HeroIndex,P.X,P.Y,P.Z,Sim->Count,int(S.Feet[Sim->Player].Deck),S.Ladders[0].Over,S.BurnDoor,S.RamWork,S.Saved,S.Lost,S.Recovered,S.SavedBlocks(),S.Exits);
    }
    constexpr float When[]={0,4,12,10.7f,8.85f,18.2f,17,8,32,2.5f,0};
    if(N>SiegeShot && A>=When[N] && !(bFilm && (N==4||N==6||N==9)))
    {
        FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Siege%d_%02d.png"),HeroIndex,N),true,false);
        SiegeShot=N;
    }
    else if(bFilm && ((N==4 && A<14)||(N==6 && A>=13 && A<23)||(N==9 && A<16)))
    {
        const FString Dir=FPaths::ProjectSavedDir()/TEXT("SiegeReel");
        IFileManager::Get().MakeDirectory(*Dir,true);
        FScreenshotRequest::RequestScreenshot(Dir/FString::Printf(TEXT("%04d.png"),Film++),true,false);
    }
    if(N==10 && Phase==EStrandPhase::Over && ++EndAge>=30) FPlatformMisc::RequestExit(false);
}

namespace
{
// What moves or comes and goes during the siege. Everything that stays put is one FKit, built once.
enum ESiegeProp { PropHorse, PropLeg, PropCivil, PropLadder, PropRam, PropBeam, PropWreck, PropBolt, PropScreen, PropBlack, PropGreen, PropCount };
struct FSiegeProp { const TCHAR* Name; int32 Most; };
constexpr FSiegeProp SiegeProps[] = {
    {TEXT("horse"),64},{TEXT("leg"),248},{TEXT("civil"),74},      // tools/field/siege.py
    {TEXT("siege_ladder"),8},{TEXT("siege_ram"),1},{TEXT("siege_beam"),1},{TEXT("siege_wreck"),2},{TEXT("siege_bolt"),1},{TEXT("siege_screen"),20},{TEXT("flag_black"),12},{TEXT("flag"),2}};      // tools/battlefield/siege_works.py
static_assert(UE_ARRAY_COUNT(SiegeProps)==PropCount,"One line for each moving piece of the siege");
constexpr float Windward=3.55f;      // which way the flags stream
}
void AStrandBattle::BuildSiege()
{
    auto* M=StrandAssets::Material(TEXT("M_FieldTown"));
    for(int K=0;K<PropCount;++K)
    {
        if(!Town::IsSiege() && K!=PropLadder && K!=PropRam) continue;      // the open battle has only the ladders and the ram
        const bool Simple=K<=PropCivil;
        auto* Asset=Simple ? StrandAssets::LoadMesh(this,{FString::Printf(TEXT("field_siege_%s_lod0.smesh"),SiegeProps[K].Name)},M) : StrandField::TownPiece(SiegeProps[K].Name);
        Keep.Add(Asset); if(Asset) MakePool(Props[K],Asset,Simple?M:nullptr,SiegeProps[K].Most,true);      // the built pieces bring their own materials
    }
    if(!Town::IsSiege()) return;
    StrandField::FKit Kit;
    auto Set=[&](const TCHAR* Name,float X,float Y,float Z,float Turn=0,float Tilt=0){ Kit.Add(Name,FTransform(FQuat(FVector::UpVector,Turn)*FQuat(FVector::ForwardVector,Tilt),ToUnreal(X,Y,Z))); };
    Set(TEXT("siege_walk"),0,19,637); Set(TEXT("siege_engine"),50,19,635);
    for(int I:{-1,1})
    {
        Set(TEXT("siege_steps"),I*27,11,658);
        const float X=I<0?-33:33, Z=I<0?538:550; Set(TEXT("siege_cover"),X,HeightAt(X,Z),Z);
        for(int K=0;K<4;++K) Set(TEXT("flag"),I*(19+K*13),19,639,Windward+.09f*FMath::Sin(K*2.f+I));
    }
    for(int K=0;K<9;++K)
    {
        // The ground rises towards the wall, and the ditch lies in that slope. Plan::Works leaves the ground whole at these two lines.
        const float X=-56+K*14, Front=HeightAt(X,568), Behind=HeightAt(X,576);
        Set(K==1?TEXT("siege_ditch_west"):K==7?TEXT("siege_ditch_east"):K%2?TEXT("siege_ditch_b"):TEXT("siege_ditch_a"),X,Front+(Behind-Front)*.375f,Ditch,0,FMath::Atan((Behind-Front)*.125f));
    }
    Kit.Build(this,Keep);
}
// The ladders and the ram of the open battle, wherever their bearers have got to.
void AStrandBattle::DrawStorm()
{
    const FStorm& S=Sim->Storm; static const float V[6]={};
    if(Props[PropLadder].Mesh) for(int K=0;K<FStorm::Many;++K)
    {
        const FLadder& L=S.Ladders[K]; if(S.Bearer[K]<0) continue;
        const FVec Foot=S.Base(K); const float Angle=S.Tilt(K), Up=S.Extra(K);
        const FQuat Lean(FVector::ForwardVector,Angle);
        Props[PropLadder].Add(At(Foot),V,Lean);
        // Where the wall is higher a second length is lashed inside the first, rung on rung.
        if(Up>0.f) Props[PropLadder].Add(ToUnreal(Foot.X,Foot.Y+Up*FMath::Sin(Angle),Foot.Z+Up*FMath::Cos(Angle)),V,Lean,FVector(.88f,1.f,1.f));
    }
    if(Props[PropRam].Mesh && S.Bearer[FStorm::Ram]>=0)
    {
        const float DX=FMath::Sin(S.RamYaw),DZ=FMath::Cos(S.RamYaw), Thrust=.7f*FMath::Pow(S.Swing,6.f)-.35f*FMath::Sin(S.Swing*UE_PI), X=S.RamX+DX*Thrust, Z=S.RamZ+DZ*Thrust;
        const float Incline=FMath::Atan2(HeightAt(X+DX*2.5f,Z+DZ*2.5f)-HeightAt(X-DX*2.5f,Z-DZ*2.5f),5.f);
        Props[PropRam].Add(ToUnreal(X,HeightAt(X,Z),Z),V,FQuat(FVector::UpVector,-S.RamYaw)*FQuat(FVector::ForwardVector,Incline));
    }
    for(int K:{PropLadder,PropRam}) if(Props[K].Mesh) Props[K].Flush();
    if(S.Over>=6 && !bWallSaid && Phase==EStrandPhase::Playing) { bWallSaid=true; Say(TEXT("The Blacks are over the wall"),3.5f); }
}
void AStrandBattle::DrawSiege()
{
    auto& S=*Story;
    static const float V[6]={};
    auto Put=[&](int I,float X,float Y,float Z,float Angle=0,float Tilt=0){
        if(Props[I].Mesh) Props[I].Add(ToUnreal(X,Y,Z),V,FQuat(FVector::UpVector,Angle)*FQuat(FVector::ForwardVector,Tilt));};
    if(!S.Broken) Put(PropBeam,0,12.55f+2*S.Lift,636);
    if(S.Built) Put(PropWreck,Barrier.X,HeightAt(Barrier.X,Barrier.Z),Barrier.Z);
    if(S.Rubble) Put(PropWreck,Frontage.X,HeightAt(Frontage.X,Frontage.Z),Frontage.Z);
    // timber screens along the wall, open where the ladders come up and before the wall engine
    // They stand still, so they are sent to the renderer only when they come or go, and the shadows they lie in are kept.
    const bool SameScreens=(Props[PropScreen].LastUsed>0)==(S.Timber>0);
    if(S.Timber>0 && !SameScreens) for(int I:{-1,1}) for(float X:{17.f,22.3f,27.6f,32.9f,43.2f,56.8f,62.1f,67.4f}) Put(PropScreen,I*X,19,633);
    if(!S.Camp) for (float X : {-93.f,-62.f,-28.f,-11.f,21.f,41.f,69.f,98.f})
        Put(PropBlack,X,HeightAt(X,417),417,Windward+.09f*FMath::Sin(X));
    for(auto& L:S.Ladders)
    {
        const FVec Foot=S.Foot(L);
        Put(PropLadder,Foot.X,Foot.Y,Foot.Z,0,S.Tilt(L));
        Put(PropBlack,L.X+5,HeightAt(L.X+5,L.Z-5),L.Z-5,Windward);
    }
    const auto Cart=S.Ram(); Put(PropRam,Cart.X,HeightAt(Cart.X,Cart.Z),Cart.Z,-Cart.Yaw,FMath::Atan(Cart.Grade));
    Put(S.Flag>=1?PropBlack:PropGreen,Market.X+4,HeightAt(Market.X+4,Market.Z),Market.Z,Windward);
    if(S.BoltLife>0) Put(PropBolt,S.Bolt.X,S.Bolt.Y,S.Bolt.Z,-FMath::Atan2(S.BoltV.X,S.BoltV.Z),FMath::Asin(S.BoltV.Unit().Y));
    if(!VillageReady) for(auto& E:S.People) if(E.Status<2 && !E.Within) Put(PropCivil,E.P.X,E.P.Y,E.P.Z,E.Group*.19f);
    if(S.Stage>=6 && !S.Family) { Put(PropCivil,S.Rider.X,S.Rider.Y,S.Rider.Z); Put(PropGreen,S.Rider.X+.5f,S.Rider.Y,S.Rider.Z,Windward); }
    auto Horse=[&](FVec P,float H,float Rate){
        Put(PropHorse,P.X,P.Y,P.Z,-H);
        for(int A:{-1,1}) for(int C:{-1,1})
        {
            float X=.21f*A,Z=.61f*C;
            Put(PropLeg,P.X+X*FMath::Cos(H)+Z*FMath::Sin(H),P.Y+1.05f,P.Z-X*FMath::Sin(H)+Z*FMath::Cos(H),-H,.53f*Rate*A*C*FMath::Sin(Clock*13+P.X));
        }
    };
    if(!Cavalry->Horsemen()) for(int I=300;I<360;++I) if(!Sim->Out[I] && !Sim->Dead[I]) Horse({Sim->X[I],Sim->Y[I],Sim->Z[I]},Sim->Yaw[I],S.Charge?1:.07f);
    if(S.Mounted && Fighter && !Cavalry->Horsemen()) Horse(Fighter->Pos,Fighter->Yaw,Fighter->Amp);
    for(auto& P:Props) if(P.Mesh && !(SameScreens && &P==&Props[PropScreen])) P.Flush();
    for(int I=0;I<2;++I)
    {
        const auto& Flight=S.Sky[3-I]; const auto& R=DragonRigs[I];
        float Row=R.Clip(I?TEXT("Glide"):TEXT("Fly")).Row(I?0.f:FMath::Frac(Clock*.8f));
        float Data[6]={Row,Row,0,0,0,float(I)};
        for(int Q=0;Q<3;++Q)
        {
            auto& P=ExtraMount[I][Q];
            if(Flight.Flying || (I && Q!=2)) P.Add(At(Flight.At),Data,FQuat(FVector::UpVector,-Flight.Heading),I?FVector(.64,.64,.47):FVector(.88));
            P.Flush();
        }
    }
}

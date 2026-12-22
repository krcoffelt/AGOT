#include "StrandGround.h"
#include "StrandLayout.h"
using namespace Strand;
extern "C" { void grid(float x0,float z0,float s,int nx,int nz,float*h,float*m,int drawn){for(int j=0;j<nz;j++)for(int i=0;i<nx;i++){float x=x0+i*s,z=z0+j*s;long k=(long)j*nx+i;h[k]=drawn?DrawnHeight(x,z):HeightAt(x,z);if(m){auto g=GroundMix(x,z);float*q=m+k*6;q[0]=g.Mud;q[1]=g.Turf;q[2]=g.Shingle;q[3]=g.Stubble;q[4]=g.Churn;q[5]=WaterTable(x,z);}}}
int solids(float*o){int n=0;for(auto&s:Solids()){float v[7]={(float)(int)s.Kind,s.X,s.Z,s.HalfX,s.HalfZ,s.Yaw,s.Size};for(int i=0;i<7;i++)o[n*7+i]=v[i];n++;}return n;}
int layout(float*o,int cap){int n=0;for(auto&l:Layout()){if(n>=cap)break;float y=(l.bLevel?0:HeightAt(l.X,l.Z))+l.Up,gx=0,gz=0;if(l.bLean){float e=.6f;gx=(HeightAt(l.X-e,l.Z)-HeightAt(l.X+e,l.Z))/(2*e);gz=(HeightAt(l.X,l.Z-e)-HeightAt(l.X,l.Z+e))/(2*e);}float v[10]={(float)(int)l.Piece,l.X,y,l.Z,l.Yaw,l.Size,l.Tip,l.Roll,gx,gz};for(int i=0;i<10;i++)o[n*10+i]=v[i];n++;}return n;}
const char*pname(int k){return PieceKind(EPiece(k)).Name;} int kinds(){return (int)EPiece::Count;} int nb(){return (int)Buildings().size();} int nf(){return (int)FireSpots().size();} }

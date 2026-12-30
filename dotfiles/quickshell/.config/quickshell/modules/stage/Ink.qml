import QtQuick
import qs

// Layer effect for a title on the liquid active card: dark or light, whichever reads on the window's colour there (shaders/ink.frag).
ShaderEffect {
    required property ActiveMark mark               // the rail's ActiveMark: the window's edge and where it is
    required property real along              // the text's place along the rail, in the rail window
    property var source
    property var strip: mark.strip
    property real side: mark.side ? 1 : 0
    property real at: (along - mark.rail.joinSpan.x) / Math.max(1, mark.rail.joinSpan.y - mark.rail.joinSpan.x)
    property real texel: mark.texel
    property color baseColor: Theme.bg
    property color dark: "#131313"
    property color light: "#ffffff"
    fragmentShader: "shaders/ink.frag.qsb"
}

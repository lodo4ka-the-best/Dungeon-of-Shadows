uniform vec2 lightPosition;
uniform float lightSize;

float terrain(vec2 samplePoint) {
    float samplePointAlpha = texture(iChannel0, samplePoint).a;
    float sampleStepped = step(0.1, samplePointAlpha);
    float returnValue = 1.0 - sampleStepped;
    // Мягкие тени: край стены не полностью чёрный
    returnValue = mix(0.98, 1.0, returnValue);
    return returnValue;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 normalizedFragCoord = fragCoord / iResolution.xy;
    vec2 normalizedLightPos = lightPosition / iResolution.xy;

    float distanceToLight = length(lightPosition - fragCoord);
    float lightAmount = 1.0 - smoothstep(0.0, lightSize, distanceToLight);

    // Ray-casting: шагаем от пикселя к игроку, ищем стены
    const int N = 300;
    for (int i = 0; i < N; i++) {
        float t = float(i) / float(N);
        vec2 samplePoint = mix(normalizedFragCoord, normalizedLightPos, t);
        float shadowAmount = terrain(samplePoint);
        lightAmount *= shadowAmount;
        if (lightAmount < 0.01) break;
    }

    vec4 blackColor = vec4(0.0, 0.0, 0.0, 1.0);
    fragColor = mix(blackColor, texture(iChannel1, normalizedFragCoord), lightAmount);
}
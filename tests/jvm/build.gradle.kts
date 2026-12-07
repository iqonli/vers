plugins {
    kotlin("jvm") version "2.1.20"
    application
}

repositories { mavenCentral() }

dependencies {
    implementation("com.google.code.gson:gson:2.11.0")
}

kotlin {
    jvmToolchain(17)
    sourceSets {
        main {
            kotlin.srcDirs("../../res/kotlin", "src/main/kotlin")
        }
    }
}

sourceSets {
    main {
        java.srcDirs("../../res/java")
    }
}

application {
    mainClass.set("VersKotlinTestKt")
}

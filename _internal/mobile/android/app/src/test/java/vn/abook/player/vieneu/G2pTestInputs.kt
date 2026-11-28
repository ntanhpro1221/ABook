package vn.abook.player.vieneu

import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import java.io.File

/** Local runs may omit the host frontend; release parity must execute every case. */
internal object G2pTestInputs {
    fun configuredPath(variable: String, rebuild: String, directory: Boolean = false,
                       value: String? = System.getenv(variable)): File? {
        if (value == null) return null
        val file = File(value)
        assertTrue("Private test input missing: $variable=$value. Use an absolute durable path. $rebuild; see tests/data/g2pgate/README.md and docs/RELEASING.md",
            value.isNotBlank() && file.isAbsolute && if (directory) file.isDirectory else file.isFile)
        return file
    }

    fun validateHostOverrides() {
        for (variable in listOf("ABOOK_SEA_G2P_LIB", "ABOOK_SEA_G2P_DICT")) {
            configuredPath(variable, "Build host inputs with scripts/prepare_sea_g2p_android.py --host-only")
        }
    }

    fun requirePrivate(file: File) {
        val root = File("../../../..").canonicalFile.toPath()
        val corpus = root.resolve("Corpus").toFile().canonicalFile
        val privateCorpus = File(corpus, ".git").exists() && file.canonicalFile.toPath().startsWith(corpus.toPath())
        assertTrue("Private fixture must stay outside public checkout or inside its independent private Corpus repository",
            !file.canonicalFile.toPath().startsWith(root) || privateCorpus)
    }

    fun requireOrSkip(message: String, available: Boolean) {
        validateHostOverrides()
        if (System.getenv("ABOOK_REQUIRE_G2P_PARITY") == "1") assertTrue(message, available)
        else assumeTrue(message, available)
    }
}

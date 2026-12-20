<?php
/**
 * Plugin Name: {{PREFIX}} {{PURPOSE}}
 * Description: Must-use plugin uploaded by the site owner through the hosting panel or FTP
 *              (wp-content/mu-plugins/). Agents prepare this file; they do not upload it.
 * Version:     {{VERSION}}
 *
 * Rollback: delete or rename this file in wp-content/mu-plugins/. MU plugins cannot be
 * deactivated from wp-admin, so keep them small and reversible.
 */

defined( 'ABSPATH' ) || exit;

if ( ! function_exists( '{{PREFIX}}_mu_boot' ) ) {
	function {{PREFIX}}_mu_boot() {
		if ( wp_doing_cron() ) {
			return;
		}
		// one concern per file; register hooks here
	}
	add_action( 'plugins_loaded', '{{PREFIX}}_mu_boot' );
}

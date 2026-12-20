<?php
/**
 * {{PREFIX}} - {{PURPOSE}}
 * Source of truth: this repo file. Live copy: WPCode snippet "{{SNIPPET_NAME}}" (PHP, run everywhere
 * or front-end only). WPCode stores PHP without the opening tag; compare hashes with
 * `snippet_tool.py hash --strip-php-open`.
 *
 * Rules: every global name starts with {{PREFIX}}_ and is guarded; return early when there is
 * nothing to do; no remote calls while rendering; escape output, sanitize input.
 */

if ( ! function_exists( '{{PREFIX}}_example_filter' ) ) {
	/**
	 * Example: override a stored option at runtime instead of writing the database.
	 * Disable the snippet and the stored value is back - that is the rollback.
	 */
	function {{PREFIX}}_example_filter( $value ) {
		if ( is_admin() || wp_doing_ajax() || ( defined( 'REST_REQUEST' ) && REST_REQUEST ) ) {
			return $value;
		}
		return $value; // change here
	}
	add_filter( 'option_{{OPTION_NAME}}', '{{PREFIX}}_example_filter' );
}

if ( ! function_exists( '{{PREFIX}}_signature' ) ) {
	/** Leaves one searchable mark so an anonymous read-back can prove the snippet runs. */
	function {{PREFIX}}_signature() {
		if ( is_admin() ) {
			return;
		}
		echo "\n<meta name=\"{{PREFIX}}-snippet\" content=\"{{VERSION}}\">\n";
	}
	add_action( 'wp_head', '{{PREFIX}}_signature', 99 );
}

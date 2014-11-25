---
published: true

titlecase: false
layout: post
title: "Story about libdispatch"
date: 2014-11-22 19:56:32 +0200
comments: true
categories: [Memory, ARC, GCD]
---

### Intro
Once upon a time i got interested in reason of why dispatch_object and ARC are compatible. It was about 2 years ago and since that moment i totally forgot about anything related to dispatch_queue and ARC.  However, about a week ago Autocomplete added `[queue isKindOfClass:]` for `dispatch_queue_t` by accident. Moreover - no errors or warning was produced!

Thats confused me for a moment but when i went to the declaration everything start to fall into place. So this post is all about my weekend's evening :)


### A little bit of history
Going back to 2011 Apple introduces [ARC](http://en.wikipedia.org/wiki/Automatic_Reference_Counting) - users don't have to use `retain`, `release` or `autorelease` anymore, weak references available, developers happy.

Year later with announce of iOS 6 Apple moving `dispatch_object` unders ARC as well. It means no more `dispatch_release` and `dispatch_retain`! Memory management code is not identical for ARC and non-ARC environment but the everything else is the same!

So how they did it?


### All in declaration
First of all lets take a look at `dispatch_queue_t` declaration:
{% codeblock lang:objc queue.h %}
DISPATCH_DECL(dispatch_queue);
{% endcodeblock  %}

Looking to `DISPATCH_DECL` declaration we can found huge number of #if, which helps to emit different code for every environment: C, Objective-C and C++.

Going forward i would like to highlight part of libdispatch's inheritance structure: root `os_object`, which provides basic memory management functionality. Then `dispatch_object` - root for `libdispatch` and number of _inherited_ objects like `dispatch_queue`, `dispatch_group` and so on. We need to understand, that under C this _inheritance_ is a fake because of C-lang nature, but the overall structure should be the same for all 3 langs.


### `NSObject<OS_dispatch_object> *` aka `dispatch_object_t`
For Objective-C if we print object's description in debugger the `OS_dispatch_queue` class will be revealed. Superclass - `OS_dispatch_object`. And it is totally not surprising from declaration of 'DISPATCH_DECL' which is in fact a macro for `OS_OBJECT_DECL_SUBCLASS(name, dispatch_object)`:
{% codeblock lang:objc object.h %}
#if OS_OBJECT_USE_OBJC
#import <objc/NSObject.h>
#define OS_OBJECT_CLASS(name) OS_##name
#define OS_OBJECT_DECL(name, ...) \
		@protocol OS_OBJECT_CLASS(name) __VA_ARGS__ \
		@end \
		typedef NSObject<OS_OBJECT_CLASS(name)> *name##_t
#define OS_OBJECT_DECL_SUBCLASS(name, super) \
		OS_OBJECT_DECL(name, <OS_OBJECT_CLASS(super)>)
{% endcodeblock %}

As you can see any `dispatch_object`'s subclass declared as:

{% codeblock lang:objc %}
@protocol OS_name <OS_dispatch_object>
@end

typedef NSObject<OS_name> *name_t;
{% endcodeblock %}

Whereas `dispatch_object` declared as:

{% codeblock lang:objc %}
@protocol OS_dispatch_object
@end

typedef NSObject<OS_dispatch_object> *dispatch_object_t;
{% endcodeblock %}


### `@interface OS_object`
So behind `dispatch_name_t` lies `NSObject<OS_dispatch_name>`. But debugger says about `OS_dispatch_name`, as a class not a protocol. Looks like someone is hidding the real declaration from us! Fortunately, [libdispatch is Open Source](http://www.opensource.apple.com/source/libdispatch/libdispatch-442.1.4/) and we can find out, who are those `OS_dispatch_object`s guys are. We're looking for some macros or declaration regarding `dispatch_object` or similar.
> You can [download libdispatch](http://www.opensource.apple.com/tarballs/libdispatch/libdispatch-442.1.4.tar.gz) and inspect source on your own. It contains a lot of stuff to look at! For example list of supported platforms has: macosx, iphoneos, iphoneossimulator, **iphoneosnano**, **iphoneosnanosimulator**.
Haven't seen them before :)

After some inspection i found, that there are some macros, which defines OS_dispatch_* classes. Lets open `dispatch_internal.h`. There we can find `DISPATCH_CLASS_DECL(queue);` among other stuff. Jump to definition opens `object_internal.h`

{% codeblock lang:objc %}
#define DISPATCH_CLASS_DECL(name) DISPATCH_SUBCLASS_DECL(name, dispatch_object)
{% endcodeblock %}

Which in fact gets expanded into:
{% codeblock lang:objc %}
@interface OS_dispatch_queue : OS_dispatch_object <OS_dispatch_queue>
@end

// here comes other stuff, that will be desсribed later
{% endcodeblock %}

So `dispatch_queue_t` simply an Obj-C class and now it is clear, why `libdispatch`'s objects are compatible with ARC.

Now lets try to find a little bit more about `OS_*` and `OS_dispatch_*` internals. To do so we need to take a look at corresponding declaration:

{% codeblock lang:objc object_private.h %}
@interface OS_object : NSObject
- (void)_xref_dispose;
- (void)_dispose;
@end
typedef OS_object *_os_object_t;
{% endcodeblock %}

Under the hood all the `OS_object` does is perform memory management handling by passing `retain`, `release` to os-object-specific retain count implementation and disposing handling. Also there is some weak-references handling, but to be honest i haven't dig it a lot, since it is out of topic.

As you remember Obj-C support for `libdispatch` implemented atop of cross-platrorm C core. Therefore in order to utilize single memory management code they simply pass all the retain-release calls to os-specific functions like `_os_object_retain` and `_os_object_release` correspondingly.

> Curious about implementation details? Check out [OS_object](http://opensource.apple.com/source/libdispatch/libdispatch-442.1.4/src/object.m) and [memory management details](http://opensource.apple.com/source/libdispatch/libdispatch-442.1.4/src/object.c)


### `@interface OS_dispatch_object`
Now lets dive into `OS_dispatch_object`:
{% codeblock lang:objc object_internal.h %}
@interface OS_dispatch_object : OS_object <OS_dispatch_object>
@end

extern struct dispatch_object_vtable_s {
	// will be covered later
} _dispatch_object_vtable;

struct dispatch_object_s {
	// will be covered later
};
{% endcodeblock %}

Things gets interesting here! Besides class declaration there are 2 extra structures, which is used during allocation! But before we look at how these structures are actually used, I would like to reveal implementation of OS_dispatch_object first:

{% codeblock lang:objc object.m %}
@implementation OS_dispatch_object

- (id)init {
	self = [super init];
	[self release];
	self = nil; // trollface.jpg
	return self;
}

- (void)_xref_dispose {
	_dispatch_xref_dispose(self);
	[super _xref_dispose];
}

- (void)_dispose {
	return _dispatch_dispose(self); // calls _os_object_dealloc()
}

- (NSString *)debugDescription {
	// nothing interesting for now
}

@end
{% endcodeblock %}

As you can see main purpose of this class is to perform some extra cleanup during disposing. Also `-init` implemented in such a funny way because of all allocation and initialization done in corresponding C-functions, like `dispatch_queue_create`.

### Allocation and Init
So what about init? How it looks like? Lets take a look at `dispatch_queue_t` as most used dispatch object (as for me):

> For this post i'll simplify code in `dispatch_queue_create`, since we're interested only in how allocation works in order to understand Objective-C compatibility nature.

{% codeblock lang:objc %}
dispatch_queue_t dispatch_queue_create(const char *label, dispatch_queue_attr_t attr)
{
	dispatch_queue_t dq = _dispatch_alloc(&_dispatch_queue_vtable, sizeof(struct dispatch_queue_s));
	_dispatch_queue_init(dq);

	// ...

	return dq;
}
{% endcodeblock %}

{% codeblock lang:objc %}

void *_dispatch_alloc(const void *vtable, size_t size)
{
	return _os_object_alloc_realized(vtable, size);
}

_os_object_t _os_object_alloc_realized(const void *cls, size_t size)
{
	// size check
	return _os_objc_alloc(cls, size);
}

id _os_objc_alloc(Class cls, size_t size)
{
	id obj;
	size -= sizeof(((struct _os_object_s *)NULL)->os_obj_isa);
	obj = class_createInstance(cls, size);
	return obj;
}

{% endcodeblock %}

As before there are two versions for alloc: one uses `calloc` and the one we're reviewing - `class_createInstance` for C and Obj-C correspondingly. For clarity and simplicity of understanding lets inline allocation into `dispatch_queue_create`:

{% codeblock lang:objc %}
dispatch_queue_t dispatch_queue_create(const char *label, dispatch_queue_attr_t attr)
{
	size_t isa_size = sizeof(((struct _os_object_s *)NULL)->os_obj_isa);
	size_t extra_instance_size = sizeof(struct dispatch_queue_s) - isa_size;
	dispatch_queue_t dq = class_createInstance(&_dispatch_queue_vtable, extra_instance_size);
	_dispatch_queue_init(dq);

	// ...

	return dq;
}
{% endcodeblock %}

What? Create instance of class that is actually a pointer to structure? Are you serious? In order to understand this line of code we need to expand `vtable`, that i've collapsed during `OS_dispatch_object` description. As you may guess there is a version of `dispatch_*_vtable` and `dispatch_*_s` for every dispatch object. Here, for example, declaration for `dispatch_object_t`:

{% codeblock lang:objc object_internal.h %}

struct dispatch_object_s;

extern struct dispatch_object_vtable_s {
	// APPL: Must match size of compiler-generated OBJC_CLASS structure rdar://10640168
	void *_os_obj_objc_class_t[5];

	unsigned long const do_type;
	const char *const do_kind;
	size_t (*const do_debug)(struct dispatch_object_s *, char *, size_t);
	void (*const do_invoke)(struct dispatch_object_s *);
	unsigned long (*const do_probe)(struct dispatch_object_s *);
	void (*const do_dispose)(struct dispatch_object_s *);
} _dispatch_object_vtable;

struct dispatch_object_s {
	const struct dispatch_object_vtable_s *do_vtable,
	int volatile do_ref_cnt,
	int volatile do_xref_cnt
	struct dispatch_object_s *volatile do_next;
	struct dispatch_queue_s *do_targetq;
	void *do_ctxt;
	void *do_finalizer;
	unsigned int volatile do_suspend_cnt;
};
{% endcodeblock %}

Does *relationship* of `struct` and `vtable` remind you anything? `vtable` used as a `Class` and the first field of `struct` is a pointer to `vtable`? Thats exactly what `NSObject` with `Class` does!

>[When a new object is created, memory for it is allocated, and its instance variables are initialized. First among the object’s variables is a pointer to its class structure. This pointer, called isa, gives the object access to its class and, through the class, to all the classes it inherits from.](https://developer.apple.com/library/ios/documentation/Cocoa/Conceptual/ObjCRuntimeGuide/Articles/ocrtHowMessagingWorks.html)

Knowing the essence of `dispatch_*_vtable` and `dispatch_*_s` lets go through allocation of `dispatch_queue_t` one more time:

{% codeblock land:objc %}
size_t isa_size = sizeof(((struct _os_object_s *)NULL)->os_obj_isa);
{% endcodeblock %}
Size of isa pointer.

{% codeblock land:objc %}
size_t extra_instance_size = sizeof(struct dispatch_queue_s) - isa_size;
{% endcodeblock %}
Size of class instance expect isa pointer.

{% codeblock land:objc %}
dispatch_queue_t dq = class_createInstance(&_dispatch_queue_vtable, extra_instance_size);
{% endcodeblock %}
New `OS_dispatch_queue` object allocated. Why do we need extra size here? Size of `dispatch_object_s` is 56 bytes (64-bits machine). However `OS_dispatch_queue` class doesn't have anything except isa pointer and instance size is equal to `sizeof(isa)`. For this case Obj-C runtime allow us to allocate extra bytes:



Does 'dispatch_object_s' remind you anything? I will not beat around the bush: as you may notice there is a comment within `dispatch_object_vtable_s` declaration, which says to honor generated Obj-C class structure. This is done for one trick, when `dispatch_queue_vtable_s` gets co-located with `OS_dispatch_queue` class structure via linker ordering and aliases. In `libdispatch.xcconfig` we can reveal them under `OBJC_LDFLAGS` key:

{% codeblock lang:objc %}
OBJC_LDFLAGS = -Wl,-upward-lobjc
-Wl,-order_file,$(SRCROOT)/xcodeconfig/libdispatch.order
-Wl,-alias_list,$(SRCROOT)/xcodeconfig/libdispatch_objc.aliases
-Wl,-unexported_symbols_list,$(SRCROOT)/xcodeconfig/libdispatch.unexport
{% endcodeblock %}

I'd like to highlight content of the
